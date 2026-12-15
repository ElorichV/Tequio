"""Stack separable AWS CDK para el Bounty WordPress / WooCommerce.

Despliega:
- DynamoDB On-Demand (PeyWpBountyTable) con TTL
- API Gateway HTTP API v2
- 4 Lambdas Python 3.12 ARM64 (sites, charges, webhooks, admin)
- Permisos minimos sobre DynamoDB y SSM Parameter Store (/wp-codi-bounty/*)
"""
from __future__ import annotations

from pathlib import Path

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integ
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

BACKEND = Path(__file__).resolve().parents[1] / "backend"
ASSET_EXCLUDE = ["tests", "tests/*", "**/__pycache__", "*.pyc", ".pytest_cache"]


class PeyWordPressBountyStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        ctx = self.node.try_get_context
        pey_mode = ctx("peyMode") or "mock"
        if pey_mode not in ("mock", "live"):
            raise ValueError("peyMode debe ser mock o live")

        table = ddb.TableV2(
            self,
            "PeyWpBountyTable",
            table_name=ctx("tableName") or None,
            partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
            billing=ddb.Billing.on_demand(),
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        ssm_prefix = "/wp-codi-bounty"
        ssm_arn = f"arn:aws:ssm:{self.region}:{self.account}:parameter{ssm_prefix}/*"
        code = lambda_.Code.from_asset(str(BACKEND), exclude=ASSET_EXCLUDE)
        common_env = {
            "TABLE_NAME": table.table_name,
            "PEY_MODE": pey_mode,
            "PEY_API_BASE_URL": "https://api.pey.mx",
            "SSM_PREFIX": ssm_prefix,
            "QR_EXPIRATION_SECONDS": str(ctx("qrExpirationSeconds") or 600),
            "HUB_INGEST_URL": str(ctx("hubIngestUrl") or ""),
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
                    actions=["ssm:GetParameter", "ssm:PutParameter"],
                    resources=[ssm_arn],
                )
            )
            return fn

        sites_fn = make_fn("WpSites", "handlers.sites.handler")
        charges_fn = make_fn("WpCharges", "handlers.charges.handler", timeout=15)
        webhooks_fn = make_fn("WpWebhooks", "handlers.webhooks.handler", timeout=15)
        admin_fn = make_fn("WpAdmin", "handlers.admin.handler")
        tickets_fn = make_fn("WpTickets", "handlers.tickets.handler")

        http_api = apigw.HttpApi(
            self,
            "WpBountyHttpApi",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[apigw.CorsHttpMethod.ANY],
                allow_headers=["content-type", "x-wp-site-id", "x-wp-timestamp", "x-wp-signature"],
            ),
        )

        route_map = [
            ("POST", "/wp/v1/sites", sites_fn, "SitesCreate"),
            ("POST", "/wp/v1/charges", charges_fn, "ChargesCreate"),
            ("GET", "/wp/v1/charges/{chargeId}", charges_fn, "ChargesGet"),
            ("POST", "/wp/v1/charges/{chargeId}/reconcile", charges_fn, "ChargesReconcile"),
            ("POST", "/webhooks/pey", webhooks_fn, "PeyWebhookDefault"),
            ("POST", "/webhooks/pey/{siteId}", webhooks_fn, "PeyWebhookSite"),
            ("GET", "/wp/v1/health", admin_fn, "AdminHealth"),
            ("GET", "/wp/v1/sites/{siteId}/metrics", admin_fn, "AdminMetrics"),
            ("GET", "/tickets/{ticketFolio}", tickets_fn, "WpTicketsGet"),
            ("POST", "/tickets/{ticketFolio}/cfdi-request", tickets_fn, "WpTicketsCfdiRequest"),
            ("PATCH", "/tickets/{ticketFolio}/cfdi-status", tickets_fn, "WpTicketsCfdiStatus"),
            ("GET", "/reports/factura-global", tickets_fn, "WpFacturaGlobal"),
        ]
        for method, path, fn, integ_id in route_map:
            http_api.add_routes(
                path=path,
                methods=[apigw.HttpMethod(method)],
                integration=integ.HttpLambdaIntegration(integ_id, fn),
            )

        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint)
        CfnOutput(self, "PeyWebhookUrl", value=f"{http_api.api_endpoint}/webhooks/pey/<siteId>")
        CfnOutput(self, "TableName", value=table.table_name)
