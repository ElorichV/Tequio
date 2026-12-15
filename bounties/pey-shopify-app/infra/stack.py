"""Stack separable AWS CDK para el Bounty Shopify.

Despliega:
- DynamoDB On-Demand (PeyShopifyBountyTable) con TTL
- API Gateway HTTP API v2
- 5 Lambdas Python 3.12 ARM64 (oauth, orders_webhook, compliance, charges, pey_webhook)
- Bucket S3 + CloudFront propio sirviendo /admin/, /pagar/shopify/ y /api/*
"""
from __future__ import annotations

from pathlib import Path

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integ
from aws_cdk import aws_cloudfront as cf
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
WEB = ROOT / "web"
ASSET_EXCLUDE = ["tests", "tests/*", "**/__pycache__", "*.pyc", ".pytest_cache"]


class PeyShopifyBountyStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        ctx = self.node.try_get_context
        pey_mode = ctx("peyMode") or "mock"
        if pey_mode not in ("mock", "live"):
            raise ValueError("peyMode debe ser mock o live")

        table = ddb.TableV2(
            self,
            "PeyShopifyBountyTable",
            table_name=ctx("tableName") or None,
            partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
            billing=ddb.Billing.on_demand(),
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        ssm_prefix = "/shopify-codi-bounty"
        ssm_arn = f"arn:aws:ssm:{self.region}:{self.account}:parameter{ssm_prefix}/*"
        code = lambda_.Code.from_asset(str(BACKEND), exclude=ASSET_EXCLUDE)
        common_env = {
            "TABLE_NAME": table.table_name,
            "PEY_MODE": pey_mode,
            "SHOPIFY_MODE": ctx("shopifyMode") or pey_mode,
            "PEY_API_BASE_URL": "https://api.pey.mx",
            "SSM_PREFIX": ssm_prefix,
            "QR_EXPIRATION_SECONDS": str(ctx("qrExpirationSeconds") or 600),
            "HUB_INGEST_URL": str(ctx("hubIngestUrl") or ""),
            "OAUTH_REDIRECT_URI": str(ctx("oauthRedirectUri") or ""),
        }

        def make_fn(name: str, handler: str, timeout: int = 10) -> lambda_.Function:
            fn = lambda_.Function(
                self,
                f"{name}Fn",
                runtime=lambda_.Runtime.PYTHON_3_12,
                architecture=lambda_.Architecture.ARM_64,
                handler=handler,
                code=code,
                memory_size=256,
                timeout=Duration.seconds(timeout),
                environment=dict(common_env),
                log_group=logs.LogGroup(
                    self,
                    f"{name}Logs",
                    retention=logs.RetentionDays.TWO_WEEKS,
                    removal_policy=RemovalPolicy.DESTROY,
                ),
            )
            table.grant_read_write_data(fn)
            fn.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["ssm:GetParameter", "ssm:PutParameter", "ssm:DeleteParameter"],
                    resources=[ssm_arn],
                )
            )
            return fn

        oauth_fn = make_fn("ShopifyOAuth", "handlers.oauth.handler")
        orders_fn = make_fn("ShopifyOrders", "handlers.orders_webhook.handler", timeout=15)
        compliance_fn = make_fn("ShopifyCompliance", "handlers.compliance.handler")
        charges_fn = make_fn("ShopifyCharges", "handlers.charges.handler", timeout=15)
        pey_wh_fn = make_fn("ShopifyPeyWebhook", "handlers.pey_webhook.handler", timeout=15)
        tickets_fn = make_fn("ShopifyTickets", "handlers.tickets.handler")

        http_api = apigw.HttpApi(
            self,
            "ShopifyBountyHttpApi",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[apigw.CorsHttpMethod.ANY],
                allow_headers=["authorization", "content-type"],
            ),
        )

        route_map = [
            ("GET", "/api/shopify/auth", oauth_fn, "ShopifyAuthStart"),
            ("GET", "/api/shopify/auth/callback", oauth_fn, "ShopifyAuthCallback"),
            ("POST", "/api/shopify/webhooks/orders-create", orders_fn, "ShopifyOrdersCreate"),
            ("POST", "/api/shopify/webhooks/compliance", compliance_fn, "ShopifyCompliance"),
            ("GET", "/api/shopify/v1/charges/{chargeId}", charges_fn, "ShopifyChargesGet"),
            ("POST", "/api/shopify/v1/charges/{chargeId}/reconcile", charges_fn, "ShopifyChargesReconcile"),
            ("POST", "/api/shopify/v1/charges/{chargeId}/pn", charges_fn, "ShopifyChargesPn"),
            ("POST", "/api/shopify/v1/admin/config", charges_fn, "ShopifyAdminConfig"),
            ("GET", "/api/shopify/v1/admin/orders", charges_fn, "ShopifyAdminOrders"),
            ("POST", "/api/webhooks/pey", pey_wh_fn, "ShopifyPeyWebhookDefault"),
            ("POST", "/api/webhooks/pey/{shopDomain}", pey_wh_fn, "ShopifyPeyWebhookShop"),
            ("GET", "/api/tickets/{ticketFolio}", tickets_fn, "ShopifyTicketsGet"),
            ("POST", "/api/tickets/{ticketFolio}/cfdi-request", tickets_fn, "ShopifyTicketsCfdiRequest"),
            ("PATCH", "/api/tickets/{ticketFolio}/cfdi-status", tickets_fn, "ShopifyTicketsCfdiStatus"),
            ("GET", "/api/reports/factura-global", tickets_fn, "ShopifyFacturaGlobal"),
        ]
        for method, path, fn, integ_id in route_map:
            http_api.add_routes(
                path=path,
                methods=[apigw.HttpMethod(method)],
                integration=integ.HttpLambdaIntegration(integ_id, fn),
            )

        site_bucket = s3.Bucket(
            self,
            "ShopifyWebBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        api_origin = origins.HttpOrigin(f"{http_api.api_id}.execute-api.{self.region}.amazonaws.com")
        spa_router = cf.Function(
            self,
            "ShopifySpaRouter",
            code=cf.FunctionCode.from_inline(
                "function handler(event){var r=event.request;var u=r.uri;"
                "if(u==='/admin'||u==='/admin/'){r.uri='/admin/index.html';}"
                "else if(u==='/pagar/shopify'||u.startsWith('/pagar/shopify/')){r.uri='/pagar/shopify/index.html';}"
                "else if(u==='/'){r.uri='/admin/index.html';}return r;}"
            ),
            runtime=cf.FunctionRuntime.JS_2_0,
        )
        distribution = cf.Distribution(
            self,
            "ShopifyDistribution",
            default_root_object="admin/index.html",
            price_class=cf.PriceClass.PRICE_CLASS_100,
            default_behavior=cf.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(site_bucket),
                viewer_protocol_policy=cf.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                compress=True,
                cache_policy=cf.CachePolicy.CACHING_OPTIMIZED,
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

        if (WEB / "admin").exists():
            s3deploy.BucketDeployment(
                self,
                "DeployShopifyAdmin",
                sources=[s3deploy.Source.asset(str(WEB / "admin"))],
                destination_bucket=site_bucket,
                destination_key_prefix="admin",
                distribution=distribution,
                distribution_paths=["/admin/*"],
            )
        if (WEB / "pagar").exists():
            s3deploy.BucketDeployment(
                self,
                "DeployShopifyPagar",
                sources=[s3deploy.Source.asset(str(WEB / "pagar"))],
                destination_bucket=site_bucket,
                destination_key_prefix="pagar/shopify",
                distribution=distribution,
                distribution_paths=["/pagar/shopify/*"],
            )

        CfnOutput(self, "AppUrl", value=f"https://{distribution.distribution_domain_name}")
        CfnOutput(self, "PayPageUrl", value=f"https://{distribution.distribution_domain_name}/pagar/shopify/")
        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint)
        CfnOutput(self, "PeyWebhookUrl", value=f"https://{distribution.distribution_domain_name}/api/webhooks/pey/<shopDomain>")
        CfnOutput(self, "TableName", value=table.table_name)
