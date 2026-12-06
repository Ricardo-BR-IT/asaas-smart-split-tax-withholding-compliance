# Asaas Smart-Split Tax & Withholding Compliance Engine (ASAAS)

Automates the complex calculation and real-time withholding of ISS, IRRF, CSLL, PIS, and COFINS on split payments, ensuring net-margin accuracy and preventing tax-liability leakage during Asaas payout cycles. Eliminates manual reconciliation errors by injecting precise tax-deducted net values directly into the Asaas API v3 split-payment payload.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/asaas/asaas-smart-split-tax-withholding-compliance
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/asaas/asaas-smart-split-tax-withholding-compliance/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/asaas/asaas-smart-split-tax-withholding-compliance`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/asaas-smart-split-tax-withholding-compliance/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
