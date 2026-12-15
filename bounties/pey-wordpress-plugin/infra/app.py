#!/usr/bin/env python3
"""Entry point de AWS CDK para el Bounty WordPress / WooCommerce."""
import os

import aws_cdk as cdk

from stack import PeyWordPressBountyStack

app = cdk.App()
PeyWordPressBountyStack(
    app,
    "PeyWordPressBountyStack",
    env=cdk.Environment(
        account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
        region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"),
    ),
    description="Pasarela CoDi para WordPress y WooCommerce (AWS CDK + Python Lambda + DynamoDB)",
)
cdk.Tags.of(app).add("project", "codi-wp-bounty")
app.synth()
