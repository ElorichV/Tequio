#!/usr/bin/env python3
"""Simulador de costo mensual en AWS us-east-1 para TequioStack (+ bounties opcionales).

Precios públicos de lista usados como supuestos (revisarlos en https://aws.amazon.com/pricing antes de citar cifras):
ver PRICES. Es una estimación: no incluye impuestos ni transferencia entre regiones.

Ejemplos:
  python estimate_aws_cost.py --preset 3
  python estimate_aws_cost.py --merchants 100 --sales-per-day 40 --api rest --secrets secretsmanager --json
  python estimate_aws_cost.py --preset 1000 --cdk-out ../infra/cdk.out
"""
import argparse
import json
import sys
from pathlib import Path

PRICES = {
    "http_api_per_m": 1.00,
    "rest_api_per_m": 3.50,
    "ws_msg_per_m": 1.00,
    "ws_conn_min_per_m": 0.25,
    "lambda_req_per_m": 0.20,
    "lambda_arm_gb_s": 0.0000133334,
    "ddb_wru_per_m": 0.625,
    "ddb_rru_per_m": 0.125,
    "ddb_gb_month": 0.25,
    "secrets_manager_secret": 0.40,
    "secrets_manager_per_10k": 0.05,
    "cf_gb": 0.085,
    "cf_https_per_10k": 0.01,
    "s3_gb": 0.023,
    "logs_ingest_gb": 0.50,
}
FREE = {"lambda_req": 1_000_000, "lambda_gb_s": 400_000, "http_api": 1_000_000, "ws_msgs": 1_000_000,
        "ws_conn_min": 750_000, "ddb_gb": 25, "cf_gb": 1024, "cf_req": 10_000_000, "s3_gb": 5, "logs_gb": 5}
PRESETS = {3: 30, 100: 40, 1000: 40}
FIXED_COST_TYPES = {
    "AWS::EC2::NatGateway": "NAT Gateway (~32 USD/mes cada uno)",
    "AWS::RDS::DBInstance": "RDS (costo fijo por hora)",
    "AWS::RDS::DBCluster": "Aurora (costo fijo por hora)",
    "AWS::ElastiCache::CacheCluster": "ElastiCache (costo fijo)",
    "AWS::EC2::Instance": "EC2 (costo fijo)",
    "AWS::ElasticLoadBalancingV2::LoadBalancer": "ALB/NLB (~16 USD/mes)",
    "AWS::EC2::VPCEndpoint": "VPC Endpoint de interfaz (~7 USD/mes por AZ)",
    "AWS::KMS::Key": "KMS CMK (1 USD/mes)",
}


def estimate(merchants: int, sales_per_day: int, api: str, secrets: str, free_tier: bool, screens: int = 2) -> dict:
    sales = merchants * sales_per_day * 30
    # Por venta: crear, 2 lecturas de estado, webhook, entrega, resumen de libreta.
    api_req = sales * 6 + merchants * 30 * 20  # + logins, resúmenes y pantallas
    sched_inv = 30 * 24 * 60 + 30 * 24 * 30  # relayer cada minuto + conciliación cada 2 minutos
    lambda_req = api_req + sched_inv
    gb_s = lambda_req * 0.25 * 0.15  # 256 MB, 150 ms promedio
    ws_msgs = sales * 5 * screens
    ws_conn_min = merchants * screens * 10 * 60 * 30  # 10 h abiertas al día
    wru = sales * 14  # transacción de pago (6 ítems x2), outbox, contadores
    rru = api_req * 3 + sched_inv * 2
    ddb_gb = sales * 3 * 2 / 1e6 * 12  # 2 KB por venta, un año de historia
    cf_req = api_req + merchants * 30 * 10
    cf_gb = merchants * 30 * 10 * 0.00015  # 150 KB por carga inicial
    logs_gb = lambda_req * 1.5e-6

    def net(value, free_key):
        return max(0.0, value - FREE[free_key]) if free_tier else value

    api_price = PRICES["http_api_per_m" if api == "http" else "rest_api_per_m"]
    lines = {
        "API Gateway " + api.upper(): net(api_req, "http_api") / 1e6 * api_price,
        "API Gateway WebSocket": net(ws_msgs, "ws_msgs") / 1e6 * PRICES["ws_msg_per_m"]
        + net(ws_conn_min, "ws_conn_min") / 1e6 * PRICES["ws_conn_min_per_m"],
        "Lambda ARM64": net(lambda_req, "lambda_req") / 1e6 * PRICES["lambda_req_per_m"]
        + net(gb_s, "lambda_gb_s") * PRICES["lambda_arm_gb_s"],
        "DynamoDB On-Demand": wru / 1e6 * PRICES["ddb_wru_per_m"] + rru / 1e6 * PRICES["ddb_rru_per_m"]
        + net(ddb_gb, "ddb_gb") * PRICES["ddb_gb_month"],
        "CloudFront": net(cf_gb, "cf_gb") * PRICES["cf_gb"] + net(cf_req, "cf_req") / 1e4 * PRICES["cf_https_per_10k"],
        "S3": net(0.01, "s3_gb") * PRICES["s3_gb"],
        "CloudWatch Logs": net(logs_gb, "logs_gb") * PRICES["logs_ingest_gb"],
    }
    if secrets == "secretsmanager":
        lines["Secrets Manager"] = (merchants * 2 + 2) * PRICES["secrets_manager_secret"] + lambda_req / 1e4 * 0.02 * PRICES["secrets_manager_per_10k"]
    else:
        lines["SSM Parameter Store Standard"] = 0.0
    total = sum(lines.values())
    return {
        "region": "us-east-1", "merchants": merchants, "salesPerDay": sales_per_day, "salesPerMonth": sales,
        "api": api, "secrets": secrets, "freeTier": free_tier,
        "lines": {k: round(v, 4) for k, v in lines.items()},
        "totalUsd": round(total, 2), "perMerchantUsd": round(total / merchants, 4) if merchants else 0,
        "usage": {"apiRequests": api_req, "lambdaInvocations": lambda_req, "wsMessages": ws_msgs, "ddbWriteUnits": wru},
    }


def inspect_cdk_out(path: Path) -> list[str]:
    alerts = []
    for tpl in sorted(path.glob("*.template.json")):
        resources = json.loads(tpl.read_text()).get("Resources", {})
        for name, res in resources.items():
            if res.get("Type") in FIXED_COST_TYPES:
                alerts.append(f"{tpl.name}: {name} -> {FIXED_COST_TYPES[res['Type']]}")
            if res.get("Type") == "AWS::DynamoDB::Table" and res.get("Properties", {}).get("BillingMode") != "PAY_PER_REQUEST":
                alerts.append(f"{tpl.name}: {name} -> DynamoDB aprovisionada (costo fijo)")
    return alerts


def table(rows: list[dict]) -> str:
    keys = list(rows[0]["lines"])
    head = ["Concepto"] + [f"{r['merchants']} comercios" for r in rows]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for k in keys:
        out.append("| " + " | ".join([k] + [f"${r['lines'][k]:.2f}" for r in rows]) + " |")
    out.append("| **Total USD/mes** | " + " | ".join(f"**${r['totalUsd']:.2f}**" for r in rows) + " |")
    out.append("| Por comercio | " + " | ".join(f"${r['perMerchantUsd']:.4f}" for r in rows) + " |")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preset", type=int, choices=sorted(PRESETS), action="append", help="3, 100 o 1000 comercios")
    p.add_argument("--merchants", type=int)
    p.add_argument("--sales-per-day", type=int, help="ventas por comercio por día")
    p.add_argument("--api", choices=["http", "rest"], default="http")
    p.add_argument("--secrets", choices=["ssm", "secretsmanager"], default="ssm")
    p.add_argument("--no-free-tier", action="store_true")
    p.add_argument("--cdk-out", type=Path, help="carpeta cdk.out para buscar recursos de costo fijo")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    scenarios = []
    if a.merchants:
        scenarios.append((a.merchants, a.sales_per_day or 40))
    for preset in a.preset or ([] if a.merchants else [3, 100, 1000]):
        scenarios.append((preset, a.sales_per_day or PRESETS[preset]))
    rows = [estimate(m, s, a.api, a.secrets, not a.no_free_tier) for m, s in scenarios]
    alerts = inspect_cdk_out(a.cdk_out) if a.cdk_out else []
    if a.json:
        print(json.dumps({"scenarios": rows, "fixedCostAlerts": alerts, "prices": PRICES}, indent=2, ensure_ascii=False))
    else:
        print(table(rows))
        print(f"\nAPI {a.api.upper()}, secretos en {a.secrets}, Free Tier {'no' if a.no_free_tier else 'sí'}. Supuestos en PRICES.")
        if a.cdk_out:
            print("\nAlertas de costo fijo:" if alerts else "\nSin recursos de costo fijo (NAT, RDS, ALB, EC2) en cdk.out.")
            for line in alerts:
                print(" -", line)
    return 1 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
