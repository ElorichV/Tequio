#!/usr/bin/env python3
import os

import aws_cdk as cdk

from tequio_infra.tequio_stack import TequioStack

app = cdk.App()
TequioStack(
    app,
    "TequioStack",
    env=cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1")),
    description="Tequio: La Base (hackaton Mexico 2026)",
)
cdk.Tags.of(app).add("project", "tequio")
app.synth()
