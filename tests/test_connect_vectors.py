"""Shared dpay Connect cases of all dpay SDKs (tests/fixtures/connect_vectors.json)."""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from dpay import ConnectClient, DPayValueError, Money, WebhookEventType, WebhookVerifier, connect
from dpay.aio import AsyncConnectClient
from dpay.connect import models
from dpay.testing import MockAsyncHttpClient, MockHttpClient
from tests import connect_vectors as vectors

EVENT_OBJECTS = (
    "payment",
    "refund",
    "recurring_payment",
    "payout",
    "merchant",
    "reverification",
    "authorization",
    "connect_seller_agreement",
    "invitation",
    "partner_payout",
)


@pytest.mark.parametrize("case", vectors.CASES, ids=vectors.name_of)
def test_case(case: dict[str, Any]) -> None:
    vectors.check(case, *vectors.run(case))


@pytest.mark.parametrize("case", vectors.CASES, ids=vectors.name_of)
async def test_case_async(case: dict[str, Any]) -> None:
    vectors.check(case, *await vectors.run_async(case))


@pytest.mark.parametrize(
    "client",
    [
        ConnectClient(api_key=vectors.API_KEY, http_client=MockHttpClient()),
        AsyncConnectClient(api_key=vectors.API_KEY, http_client=MockAsyncHttpClient()),
    ],
    ids=["sync", "async"],
)
def test_every_method_has_a_case(client: object) -> None:
    methods = {
        f"{name}.{method}"
        for name, service in vars(client).items()
        if type(service).__module__ == "dpay.connect.service"
        for method, _ in inspect.getmembers(service, inspect.ismethod)
        if not method.startswith("_")
    }
    covered = {
        f"{case['call']['service']}.{vectors.snake_case(case['call']['method'])}" for case in vectors.CASES
    }
    assert methods == covered


DATA_TYPES: dict[str, Any] = {
    "onboarding.create": connect.NewOnboardingData,
    "onboarding.updateCompany": connect.CompanyData,
    "onboarding.updateBankAccount": connect.BankAccountData,
    "onboarding.updateIdentity": connect.IdentityData,
    "onboarding.addBeneficiary": connect.BeneficiaryData,
    "invitations.create": connect.InvitationData,
    "activation.start": connect.ActivationData,
    "activation.verifyOwner": connect.OwnerVerificationData,
}


def test_typed_data_know_every_field_of_the_vectors() -> None:
    checked = set()
    for case in vectors.CASES:
        call = case["call"]
        if "data" in call["args"]:
            method = f"{call['service']}.{call['method']}"
            assert set(call["args"]["data"]) <= set(DATA_TYPES[method].__annotations__), case["name"]
            checked.add(method)
    assert checked == set(DATA_TYPES)


def _models() -> list[type[Any]]:
    return [
        item
        for name, item in vars(models).items()
        if inspect.isclass(item)
        and issubclass(item, models.ConnectModel)
        and item is not models.ConnectModel
        and not name.startswith("_")
    ]


@pytest.mark.parametrize("model", _models(), ids=lambda model: model.__name__)
def test_every_accessor_reads_its_own_field(model: Any) -> None:
    """The vectors do not compare every field with a value that differs from the default of a missing one."""
    computed = {"is_final", "is_succeeded", "is_failed", "is_pending", "is_complete"}
    probes: tuple[Any, ...] = (
        "probe",
        "7.50",
        "EUR",
        7,
        1,
        True,
        ["probe"],
        [{}],
        {"id": 7, "count": 7, "page": 7},
    )
    wrapper = vectors.WRAPPED.get(model)
    for name in vectors.properties(model):
        if name in computed:
            continue
        field = vectors.RENAMED.get(model, {}).get(name, name)
        values = [{field: probe} for probe in probes]
        read = [vectors.to_api(getattr(model(v if wrapper is None else {wrapper: v}), name)) for v in values]
        assert any(value != vectors.to_api(getattr(model({}), name)) for value in read), name


def test_every_model_is_exported() -> None:
    assert {model.__name__ for model in _models()} <= set(connect.__all__)


@pytest.mark.parametrize("key", vectors.API_KEYS["valid"])
def test_valid_api_key(key: str) -> None:
    ConnectClient(api_key=key)
    AsyncConnectClient(api_key=key, http_client=MockAsyncHttpClient())


@pytest.mark.parametrize("key", vectors.API_KEYS["invalid"])
@pytest.mark.parametrize("client", [ConnectClient, AsyncConnectClient])
def test_invalid_api_key(client: Any, key: str) -> None:
    with pytest.raises(DPayValueError) as error:
        client(api_key=key)
    if key != "":
        assert key not in str(error.value)


@pytest.mark.parametrize("delivery", vectors.WEBHOOKS["deliveries"], ids=vectors.name_of)
def test_webhook(delivery: dict[str, Any]) -> None:
    expect = delivery["expect"]
    arguments = (delivery["raw_body"], delivery["headers"], delivery["secrets"], 300, vectors.WEBHOOKS["now"])
    if "error" in expect:
        with pytest.raises(vectors.ERRORS[expect["error"]["class"]]):
            WebhookVerifier.construct_event(*arguments)
        return

    event = WebhookVerifier.construct_event(*arguments)
    actual = {
        "id": event.id,
        "type": event.type,
        "livemode": event.is_livemode,
        "service": event.service,
        "merchant_ref": event.merchant_ref,
        "object_type": event.object_type,
    }
    vectors.assert_same({key: value for key, value in expect.items() if key != "object"}, actual, "event")
    for name in EVENT_OBJECTS:
        item = getattr(event, name)
        if name != expect["object_type"]:
            assert item is None, name
            continue
        for field, value in expect["object"].items():
            got = getattr(item, field)
            vectors.assert_same(value, got.minor if isinstance(got, Money) else got, field)
        assert item.raw is event.object


def test_event_types() -> None:
    types = vectors.WEBHOOKS["event_types"]
    assert list(WebhookEventType.PARTNER) == types["partner"]
    assert list(WebhookEventType.MERCHANT) == types["merchant"]
