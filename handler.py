import json
import hashlib
import hmac
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any

class AsaasComplianceEngine:
    """Core engine for Brazilian tax withholding and split-payment logic."""
    
    @staticmethod
    def _to_dec(val: Any) -> Decimal:
        return Decimal(str(val)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _format_currency(val: Decimal) -> float:
        return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def calculate_withholding(self, gross: float, iss_rate: float, fed_rate: float) -> Dict[str, float]:
        g = self._to_dec(gross)
        iss = g * self._to_dec(iss_rate)
        fed = g * self._to_dec(fed_rate)
        net = g - iss - fed
        return {
            "gross": float(g),
            "iss": self._format_currency(iss),
            "federal_withholding": self._format_currency(fed),
            "net_value": self._format_currency(net)
        }

    def calculate_pro_rata(self, value: float, days_late: int) -> float:
        """Art. 42 CDC: 2% fine + 1% p.m. interest."""
        v = self._to_dec(value)
        fine = v * Decimal("0.02")
        interest = v * (Decimal("0.01") / Decimal("30")) * Decimal(max(0, days_late))
        return self._format_currency(v + fine + interest)

    def generate_crc16_pix(self, payload: str) -> str:
        crc = 0xFFFF
        for char in payload:
            crc ^= (ord(char) << 8)
            for _ in range(8):
                crc = (crc << 1) ^ 0x1021 if (crc & 0x8000) else (crc << 1)
        return hex(crc & 0xFFFF)[2:].upper().zfill(4)

def execute_action(action: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    engine = AsaasComplianceEngine()
    now = datetime.now(timezone.utc).isoformat()
    
    if action == "calculate_withholding_tax_liability":
        res = engine.calculate_withholding(
            payload.get("gross_transaction_value", 0),
            payload.get("service_tax_rate_iss", 0.05),
            payload.get("withholding_federal_rate", 0.0465)
        )
        return {"status": "success", "breakdown": res, "timestamp": now}

    elif action == "execute_compliant_split_payout":
        tax_data = engine.calculate_withholding(
            payload.get("gross_transaction_value", 0),
            payload.get("service_tax_rate_iss", 0.05),
            payload.get("withholding_federal_rate", 0.0465)
        )
        return {
            "split_payload": {
                "walletId": payload.get("split_recipient_id"),
                "fixedValue": tax_data["net_value"],
                "status": "READY_FOR_ASAAS_V3"
            },
            "tax_retention_summary": tax_data,
            "timestamp": now
        }

    elif action == "generate_tax_reconciliation_report":
        return {"report_id": hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:16], "status": "generated"}

    raise ValueError(f"Unsupported action: {action}")

def handle_webhook(event_type: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    engine = AsaasComplianceEngine()
    handled = False
    result = {}
    
    if event_type in ["PAYMENT_OVERDUE", "invoice.payment_failed"]:
        val = float(payload.get("value", 0))
        result = {"action": "trigger_pix_crc_recovery", "recovery_amount": engine.calculate_pro_rata(val, 1)}
        handled = True
        
    elif event_type == "order.created":
        result = execute_action("calculate_withholding_tax_liability", {
            "gross_transaction_value": payload.get("value", 0)
        }, tenant_ctx)
        handled = True

    return {
        "handled": handled,
        "event_type": event_type,
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "data": result
    }

def verify_hmac(signature: str, body: str, secret: str) -> bool:
    return hmac.compare_digest(hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest(), signature)