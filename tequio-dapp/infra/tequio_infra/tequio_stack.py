"""TequioStack: La Base (HTTP API v2 + WebSocket + Lambda Python 3.12 ARM64 + DynamoDB + SSM + S3/CloudFront).

Sin NAT, sin VPC, sin RDS: costo fijo cercano a cero (docs/research/06).
"""
from __future__ import annotations

import json
from pathlib import Path

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
)
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integ
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cf
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
APPS = ROOT / "apps"
RELAYER_DEPS = Path(__file__).resolve().parents[1] / ".build" / "relayer-deps"
ASSET_EXCLUDE = ["tests", "tests/*", "**/__pycache__", "*.pyc", ".pytest_cache"]


class TequioStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        ctx = self.node.try_get_context
        pey_mode = ctx("peyMode") or "mock"
        if pey_mode not in ("mock", "live"):
            raise ValueError("peyMode must be mock or live")
        retain = str(ctx("retainData") or "false").lower() == "true"

        table = ddb.TableV2(
            self, "TequioTable",
            table_name=ctx("tableName") or None,
            partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
            billing=ddb.Billing.on_demand(),
            time_to_live_attribute="ttl",
            point_in_time_recovery_specification=ddb.PointInTimeRecoverySpecification(point_in_time_recovery_enabled=retain),
            removal_policy=RemovalPolicy.RETAIN if retain else RemovalPolicy.DESTROY,
            global_secondary_indexes=[
                ddb.GlobalSecondaryIndexPropsV2(
                    index_name=idx,
                    partition_key=ddb.Attribute(name=f"{idx}PK", type=ddb.AttributeType.STRING),
                    sort_key=ddb.Attribute(name=f"{idx}SK", type=ddb.AttributeType.STRING),
                )
                for idx in ("GSI1", "GSI2")
            ],
        )

        ssm_prefix = "/tequio"
        ssm_arn = f"arn:aws:ssm:{self.region}:{self.account}:parameter{ssm_prefix}/*"
        code = lambda_.Code.from_asset(str(BACKEND), exclude=ASSET_EXCLUDE)
        common_env = {
            "TABLE_NAME": table.table_name,
            "PEY_MODE": pey_mode,
            "PEY_API_BASE_URL": "https://api.pey.mx",
            "SSM_PREFIX": ssm_prefix,
            "DEMO_ACCOUNT_ID": ctx("demoAccountId") or "puesto-rosa-01",
            "ALLOW_SIGNUP": str(ctx("allowSignup") or "false"),
            "ALLOW_DEMO_SIMULATION": str(ctx("allowDemoSimulation") or "false"),
            "TEQUIO_REGISTRY_ADDRESS": ctx("registryAddress") or "",
            "BASE_SEPOLIA_RPC_URL": ctx("rpcUrl") or "https://sepolia.base.org",
            "BASE_SEPOLIA_FALLBACK_RPC_URL": ctx("rpcFallbackUrl") or "https://base-sepolia-rpc.publicnode.com",
            "QR_EXPIRATION_SECONDS": str(ctx("qrExpirationSeconds") or 600),
            "UDI_VALUE_MXN": str(ctx("udiValueMxn") or "8.980803"),
        }

        def fn(name: str, handler: str, *, timeout: int = 10, memory: int = 256, layers=None) -> lambda_.Function:
            f = lambda_.Function(
                self, f"{name}Fn",
                runtime=lambda_.Runtime.PYTHON_3_12,
                architecture=lambda_.Architecture.ARM_64,
                handler=handler,
                code=code,
                memory_size=memory,
                timeout=Duration.seconds(timeout),
                environment=dict(common_env),
                layers=layers or [],
                log_group=logs.LogGroup(self, f"{name}Logs", retention=logs.RetentionDays.TWO_WEEKS,
                                        removal_policy=RemovalPolicy.DESTROY),
            )
            table.grant_read_write_data(f)
            f.add_to_role_policy(iam.PolicyStatement(actions=["ssm:GetParameter", "ssm:PutParameter", "ssm:DeleteParameter"], resources=[ssm_arn]))
            return f

        http_api = apigw.HttpApi(
            self, "TequioHttpApi",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=(ctx("allowedOrigins") or "http://localhost:5173").split(","),
                allow_methods=[apigw.CorsHttpMethod.ANY],
                allow_headers=["authorization", "content-type"],
                max_age=Duration.hours(1),
            ),
        )
        http_api.default_stage.node.default_child.add_property_override(
            "DefaultRouteSettings", {"ThrottlingBurstLimit": 50, "ThrottlingRateLimit": 20})

        routes = json.loads((BACKEND / "routes.json").read_text())
        api_fns: dict[str, lambda_.Function] = {}
        for module, keys in routes.items():
            f = fn(module.title().replace("_", ""), f"handlers.{module}.handler")
            api_fns[module] = f
            integration = integ.HttpLambdaIntegration(f"{module}Integration", f)
            for key in keys:
                method, path = key.split(" ", 1)
                http_api.add_routes(path=path, methods=[apigw.HttpMethod(method)], integration=integration)

        ws_fn = fn("Ws", "handlers.ws.handler")
        ws_api = apigw.WebSocketApi(
            self, "TequioWsApi",
            connect_route_options=apigw.WebSocketRouteOptions(integration=integ.WebSocketLambdaIntegration("WsConnect", ws_fn)),
            disconnect_route_options=apigw.WebSocketRouteOptions(integration=integ.WebSocketLambdaIntegration("WsDisconnect", ws_fn)),
            default_route_options=apigw.WebSocketRouteOptions(integration=integ.WebSocketLambdaIntegration("WsDefault", ws_fn)),
        )
        ws_stage = apigw.WebSocketStage(self, "TequioWsStage", web_socket_api=ws_api, stage_name="prod", auto_deploy=True,
                                        throttle=apigw.ThrottleSettings(rate_limit=20, burst_limit=50))

        relayer_layers = []
        if RELAYER_DEPS.exists():
            relayer_layers.append(lambda_.LayerVersion(
                self, "RelayerDeps", code=lambda_.Code.from_asset(str(RELAYER_DEPS)),
                compatible_runtimes=[lambda_.Runtime.PYTHON_3_12],
                compatible_architectures=[lambda_.Architecture.ARM_64],
                description="eth-account para firmar en Base Sepolia"))
        relayer_fn = fn("Relayer", "handlers.relayer.handler", timeout=60, layers=relayer_layers)
        relayer_fn.add_environment("RELAYER_MODE", ctx("relayerMode") or ("live" if relayer_layers and pey_mode == "live" else "mock"))
        reconcile_fn = fn("Reconcile", "handlers.reconcile.handler", timeout=60)
        events.Rule(self, "RelayerSchedule", schedule=events.Schedule.rate(Duration.minutes(1)),
                    targets=[targets.LambdaFunction(relayer_fn)])
        events.Rule(self, "ReconcileSchedule", schedule=events.Schedule.rate(Duration.minutes(2)),
                    targets=[targets.LambdaFunction(reconcile_fn)])

        callback = f"https://{ws_api.api_id}.execute-api.{self.region}.amazonaws.com/{ws_stage.stage_name}"
        for f in [*api_fns.values(), relayer_fn, reconcile_fn, ws_fn]:
            f.add_environment("WS_CALLBACK_URL", callback)
            ws_api.grant_manage_connections(f)

        site_bucket = s3.Bucket(
            self, "SiteBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        api_origin = origins.HttpOrigin(f"{http_api.api_id}.execute-api.{self.region}.amazonaws.com")
        headers = cf.ResponseHeadersPolicy(
            self, "SecurityHeaders",
            security_headers_behavior=cf.ResponseSecurityHeadersBehavior(
                content_type_options=cf.ResponseHeadersContentTypeOptions(override=True),
                frame_options=cf.ResponseHeadersFrameOptions(frame_option=cf.HeadersFrameOption.DENY, override=True),
                referrer_policy=cf.ResponseHeadersReferrerPolicy(
                    referrer_policy=cf.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN, override=True),
                strict_transport_security=cf.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.days(365), include_subdomains=True, override=True),
            ),
        )
        spa_router = cf.Function(
            self, "SpaRouter",
            code=cf.FunctionCode.from_inline(
                "function handler(event){var r=event.request;var u=r.uri;"
                "if(u==='/desktop'){r.uri='/desktop/index.html';}"
                "else if(u.startsWith('/desktop/')&&u.indexOf('.')<0){r.uri='/desktop/index.html';}"
                "else if(u.endsWith('/')){r.uri=u+'index.html';}return r;}"),
            runtime=cf.FunctionRuntime.JS_2_0,
        )
        domain_name = ctx("domainName") or ""
        cert_arn = ctx("certificateArn") or ""
        dist_kwargs: dict = {}
        if domain_name and cert_arn:
            dist_kwargs["domain_names"] = [domain_name]
            dist_kwargs["certificate"] = acm.Certificate.from_certificate_arn(self, "CustomDomainCert", cert_arn)

        distribution = cf.Distribution(
            self, "SiteDistribution",
            default_root_object="index.html",
            price_class=cf.PriceClass.PRICE_CLASS_100,
            **dist_kwargs,
            default_behavior=cf.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(site_bucket),
                viewer_protocol_policy=cf.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                compress=True,
                cache_policy=cf.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=headers,
                function_associations=[cf.FunctionAssociation(function=spa_router, event_type=cf.FunctionEventType.VIEWER_REQUEST)],
            ),
            additional_behaviors={
                "/api/*": cf.BehaviorOptions(
                    origin=api_origin,
                    viewer_protocol_policy=cf.ViewerProtocolPolicy.HTTPS_ONLY,
                    allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                    cache_policy=cf.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=cf.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                ),
            },
        )

        # Sube los builds de Antigravity si existen (apps/site, apps/desktop -> /, /desktop).
        for app, prefix in (("site", ""), ("desktop", "desktop")):
            dist = APPS / app / "dist"
            if dist.exists():
                s3deploy.BucketDeployment(
                    self, f"Deploy{app.title()}", sources=[s3deploy.Source.asset(str(dist))], destination_bucket=site_bucket,
                    destination_key_prefix=prefix or None, distribution=distribution,
                    distribution_paths=[f"/{prefix}*" if prefix else "/index.html"], prune=False)

        CfnOutput(self, "HttpApiUrl", value=http_api.api_endpoint)
        CfnOutput(self, "WebSocketUrl", value=ws_stage.url)
        CfnOutput(self, "SiteUrl", value=f"https://{distribution.distribution_domain_name}")
        CfnOutput(self, "PeyWebhookUrl", value=f"https://{distribution.distribution_domain_name}/api/webhooks/pey/<accountId>")
        CfnOutput(self, "TableName", value=table.table_name)
