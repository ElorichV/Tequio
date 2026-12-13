#!/usr/bin/env python3
"""Entry point de AWS CDK para el Bounty Shopify."""
import os

import aws_cdk as cdk

from stack import PeyShopifyBountyStack

app = cdk.App()
PeyShopifyBountyStack(
    app,
    "PeyShopifyBountyStack",
    env=cdk.Environment(
        account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
        region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"),
    ),
    description="Conector CoDi para Shopify (AWS CDK + Python Lambda + DynamoDB + CloudFront propio)",
)
cdk.Tags.of(app).add("project", "codi-shopify-bounty")
app.synth()
