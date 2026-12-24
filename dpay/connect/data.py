"""Request data of the partner API, named by the API fields and sent exactly as given: a missing key is not
sent, ``None`` is sent as null. The API validates them."""

from __future__ import annotations

from typing import TypedDict


class _NewOnboardingRef(TypedDict):
    # Your own reference of the seller: at most 128 letters, digits, ".", "_", "-"
    partner_external_ref: str


class NewOnboardingData(_NewOnboardingRef, total=False):
    first_name: str
    last_name: str
    email: str
    # 9 digits without a country prefix
    phone: str
    # Needed only when you have several channels
    channel: str | None
    # ``Consent.id`` of the accepted consents
    consents: list[int]


class CompanyData(TypedDict, total=False):
    has_nip: bool
    nip: str
    company_name: str
    registration_type: int
    street: str
    street_number: str
    apartment_number: str | None
    postal_code: str
    city: str
    voivodeship: str | None
    country_code: str
    company_has_other_correspondence_address: bool | None
    company_correspondence_street: str
    company_correspondence_street_number: str
    company_correspondence_apartment_number: str | None
    company_correspondence_postal_code: str
    company_correspondence_city: str
    company_correspondence_voivodeship: str | None
    company_correspondence_country_code: str


class BankAccountData(TypedDict, total=False):
    account_number: str
    no_website: bool | None
    url_address: str | None
    # Whole PLN
    turnover: int
    # Whole PLN
    avg_transaction_value: int
    monthly_transactions: int
    relationship_purpose: bool
    shop_industry_id: int
    shop_industry_description: str | None
    no_activity_code: bool | None
    main_activity_code: str | None
    main_activity_description: str | None


class _PersonData(TypedDict, total=False):
    pesel: str
    document_issuing_country: str
    document_serial: str
    street: str
    street_number: str
    apartment_number: str | None
    postal_code: str
    city: str
    voivodeship: str | None
    country_code: str
    country_of_birth: str
    citizenships: list[str]
    has_other_registered_address: bool
    registered_street: str
    registered_street_number: str
    registered_apartment_number: str | None
    registered_postal_code: str
    registered_city: str
    registered_voivodeship: str | None
    registered_country_code: str
    has_other_correspondence_address: bool
    correspondence_street: str
    correspondence_street_number: str
    correspondence_apartment_number: str | None
    correspondence_postal_code: str
    correspondence_city: str
    correspondence_voivodeship: str | None
    correspondence_country_code: str


class IdentityData(_PersonData, total=False):
    # 1 national ID card, 2 residence card, 3 passport
    document_type: int
    document_issuer: str
    document_expiration_date: str


class BeneficiaryData(_PersonData, total=False):
    first_name: str
    last_name: str
    pep: bool
    # 1 national ID card, 4 passport (other values than in IdentityData)
    document_type: int
    # Another name than in IdentityData
    document_expiration: str
    wealth_sources: list[str]
    wealth_sources_other: str | None
    bo_basis: str | None
    bo_ownership_percent: float | None
    bo_control_path: str | None
    control_rights: list[str] | None
    control_rights_note: str | None


class InvitationData(TypedDict, total=False):
    # ``Invitation.ROLE_*``
    role: str
    first_name: str
    last_name: str
    email: str
    # 9 digits without a country prefix
    phone: str
    external_ref: str | None
    # ``UploadedDocument.document_id`` of the power of attorney
    power_of_attorney_document_id: int | None


class ActivationData(TypedDict, total=False):
    # ``ActivationBank.bank_id``
    bank_id: str
    # ``AccountVariant``
    account_variant: str | None
    promo_code: str | None


class OwnerVerificationData(TypedDict, total=False):
    bank_id: str | None
    account_variant: str | None
