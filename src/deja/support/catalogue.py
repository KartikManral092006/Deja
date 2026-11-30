from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Fix:
    fix_id: str
    title: str
    runbook: str | None

    @property
    def documented(self) -> bool:
        return self.runbook is not None


FIXES: tuple[Fix, ...] = (
    Fix(
        fix_id="clear_device_binding",
        title="Clear the app's device binding so the customer can register again",
        runbook=None,
    ),
    Fix(
        fix_id="enable_international_usage",
        title="Enable international usage on the debit card",
        runbook=(
            "When a debit card is declined abroad or on a foreign website, check whether "
            "international usage is switched off. Enable it for the customer's travel dates "
            "after the usual identity check."
        ),
    ),
    Fix(
        fix_id="explain_preauth_hold",
        title="Explain a temporary pre-authorisation hold that reverses on its own",
        runbook=None,
    ),
    Fix(
        fix_id="raise_upi_dispute",
        title="Raise a UPI dispute for a debit the payee did not receive",
        runbook=(
            "When a UPI payment is debited from the customer but the payee says nothing "
            "arrived, raise a UPI dispute on that transaction. Do not ask the customer to "
            "pay again. Most such debits are reversed automatically once the dispute is "
            "raised."
        ),
    ),
    Fix(
        fix_id="regenerate_statement",
        title="Regenerate the e-statement for the missing month",
        runbook=None,
    ),
    Fix(
        fix_id="reset_email_bounce_flag",
        title="Reset the bounced-email flag on the customer's profile",
        runbook=None,
    ),
    Fix(
        fix_id="reset_upi_pin",
        title="Reset the UPI PIN using the debit card",
        runbook=(
            "When the UPI PIN is locked after wrong attempts, guide the customer to reset it "
            "in the app with their debit card details. Never ask for the PIN or the OTP."
        ),
    ),
    Fix(
        fix_id="resync_kyc_profile",
        title="Re-sync the customer's profile with the central KYC registry",
        runbook=None,
    ),
    Fix(
        fix_id="reupload_kyc_documents",
        title="Ask the customer to re-upload KYC documents",
        runbook=(
            "When a KYC update has been pending for more than a week, the uploaded documents "
            "were usually unreadable. Ask the customer to upload clear copies again through "
            "the app."
        ),
    ),
    Fix(
        fix_id="revoke_duplicate_mandate",
        title="Revoke the duplicate AutoPay mandate and refund the second debit",
        runbook=None,
    ),
    Fix(
        fix_id="trace_merchant_refund",
        title="Trace a merchant refund with the acquiring bank",
        runbook=(
            "When a merchant confirms a refund that has not reached the customer, take the "
            "merchant's refund reference and trace it with the acquiring bank. Share the "
            "trace reference with the customer."
        ),
    ),
)

FIXES_BY_ID: dict[str, Fix] = {fix.fix_id: fix for fix in FIXES}
