import pytest
from handler import execute_action, handle_webhook

@pytest.fixture
def base_payload():
    return {
        "gross_transaction_value": 1500.0,
        "service_tax_rate_iss": 0.05,
        "withholding_federal_rate": 0.0465,
        "split_recipient_id": "cus_000123456789",
        "apply_pro_rata_interest": True,
        "enable_automatic_nfe_issuance": True,
        "currency": "BRL"
    }

def test_calculate_withholding_tax_liability_invariants(base_payload):
    """Verifies exact numeric calculations for standard B2B transaction."""
    result = execute_action("calculate_withholding_tax_liability", base_payload, {})
    
    assert result["status"] == "success"
    breakdown = result["breakdown"]
    # 1500 * 0.05 = 75.0
    # 1500 * 0.0465 = 69.75
    # 1500 - 75 - 69.75 = 1355.25
    assert breakdown["gross"] == 1500.0
    assert breakdown["iss"] == 75.0
    assert breakdown["federal_withholding"] == 69.75
    assert breakdown["net_value"] == 1355.25
    assert "timestamp" in result

def test_execute_compliant_split_payout_edge_cases():
    """Tests split payout logic with high-precision edge case values."""
    payload = {
        "gross_transaction_value": 10000.55,
        "service_tax_rate_iss": 0.02,
        "withholding_federal_rate": 0.01,
        "split_recipient_id": "cus_999"
    }
    result = execute_action("execute_compliant_split_payout", payload, {})
    
    split = result["split_payload"]
    assert split["walletId"] == "cus_999"
    assert split["status"] == "READY_FOR_ASAAS_V3"
    # 10000.55 * 0.02 = 200.011 -> 200.01
    # 10000.55 * 0.01 = 100.0055 -> 100.01
    # 10000.55 - 200.01 - 100.01 = 9700.53
    assert split["fixedValue"] == 9700.53

def test_handle_webhook_logic():
    """Verifies webhook event processing for overdue payments."""
    payload = {"value": 1000.0}
    result = handle_webhook("PAYMENT_OVERDUE", payload, {})
    
    assert result["handled"] is True
    assert result["event_type"] == "PAYMENT_OVERDUE"
    # 1000 + 2% (20) + 1% p.m. interest for 1 day (1000 * 0.01 / 30 * 1 = 0.3333)
    # 1000 + 20 + 0.33 = 1020.33
    assert result["data"]["recovery_amount"] == 1020.33
    assert result["data"]["action"] == "trigger_pix_crc_recovery"

def test_boundary_and_invalid_values():
    """Tests resilience against zero values and unsupported actions."""
    # Test zero values
    zero_payload = {"gross_transaction_value": 0.0}
    res = execute_action("calculate_withholding_tax_liability", zero_payload, {})
    assert res["breakdown"]["net_value"] == 0.0
    
    # Test unsupported action
    with pytest.raises(ValueError, match="Unsupported action: INVALID_ACTION"):
        execute_action("INVALID_ACTION", {}, {})

def test_reconciliation_report_consistency():
    """Verifies report generation produces consistent hashes."""
    payload = {"id": "test_123"}
    res1 = execute_action("generate_tax_reconciliation_report", payload, {})
    res2 = execute_action("generate_tax_reconciliation_report", payload, {})
    
    assert res1["report_id"] == res2["report_id"]
    assert len(res1["report_id"]) == 16
    assert res1["status"] == "generated"

def test_webhook_order_created_integration():
    """Verifies order.created triggers tax calculation correctly."""
    payload = {"value": 2000.0}
    result = handle_webhook("order.created", payload, {})
    
    assert result["handled"] is True
    assert result["data"]["status"] == "success"
    assert result["data"]["breakdown"]["gross"] == 2000.0
    assert result["data"]["breakdown"]["net_value"] == 1807.0 # 2000 - 100 - 93.0