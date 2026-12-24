from __future__ import annotations


class OnboardingStatus:
    """Known values of the onboarding status. The list is open - treat an unknown value as "in progress"."""

    # Draft created, contact not verified.
    STARTED = "started"
    IN_PROGRESS = "in_progress"
    # Agreement ready, nobody signed yet.
    AWAITING_SIGNATURE = "awaiting_signature"
    PARTIALLY_SIGNED = "partially_signed"
    # All signatures collected.
    AGREEMENT_SIGNED = "agreement_signed"
    # Waiting for the activation payment.
    PENDING_TRANSFER = "pending_transfer"
    # Account active.
    COMPLETED = "completed"
    UNDER_REVIEW = "under_review"
    # Blocked, or the relationship has ended (also after ``completed``).
    BLOCKED = "blocked"


class BankPurpose:
    """``purpose`` of ``activation.banks()``."""

    ACTIVATION_PAYMENT = "activation_payment"
    ACCOUNT_OWNERSHIP = "account_ownership"


class AccountVariant:
    """``account_variant`` of ``activation.start()`` and ``activation.verify_owner()``."""

    RETAIL = "retail"
    COMPANY = "company"
