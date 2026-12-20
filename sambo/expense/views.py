from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from dateutil.relativedelta import relativedelta
from django.core.exceptions import BadRequest
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from sambo import honeypot

from . import components
from .forms import ExpenseForm
from .models import Bill, Expense

if TYPE_CHECKING:
    from uuid import UUID


def _today() -> date:
    return timezone.now().date()


def _hx_redirect_to_bill(bill_identifier: UUID) -> HttpResponse:
    return HttpResponse(headers={"HX-Redirect": reverse("bill", args=[bill_identifier])})


def bill(request: HttpRequest, bill_identifier: UUID | None = None) -> HttpResponse:
    bill_instance = get_object_or_404(Bill.objects, identifier=bill_identifier) if bill_identifier else Bill()
    today = _today()

    if request.method == "GET":
        if bill_identifier is None:
            raise BadRequest("Expected a bill identifier")
        if request.GET.get("action") == "copy":
            if "spent_at" in request.GET:
                spent_at = date.fromisoformat(str(request.GET["spent_at"]))
            else:
                last_month = today - relativedelta(months=1)
                spent_at = date(last_month.year, last_month.month, 1)

            return HttpResponse(components.copy_page(request, bill_instance, spent_at))

        return HttpResponse(components.bill_page(request, bill_instance, today))

    if request.method == "POST":
        if bill_identifier is None:
            if "name" not in request.POST:
                raise BadRequest("Expected a bill name")

            if honeypot.is_absent(request):
                return honeypot.respond()

            assert bill_instance.pk is None
            bill_instance.name = request.POST["name"]
            bill_instance.save()
            return _hx_redirect_to_bill(bill_instance.identifier)

        if "action" not in request.POST or "expenses" not in request.POST:
            return HttpResponse(status=400)

        assert request.POST["action"] == "copy"

        # error[missing-attribute]: Object of type `Bill` has no attribute `expenses`
        bill_instance.expenses.bulk_create(  # ty:ignore[missing-attribute]
            Expense(
                description=expense.description,
                spent_at=date(
                    today.year,
                    today.month,
                    min(expense.spent_at.day, calendar.monthrange(today.year, today.month)[1]),
                ),
                paid_by="",
                amount=0,
                bill=bill_instance,
            )
            # error[missing-attribute]: Object of type `Bill` has no attribute `expenses`
            for expense in bill_instance.expenses.filter(pk__in=(int(x) for x in request.POST.getlist("expenses")))  # ty: ignore[missing-attribute]
        )
        return _hx_redirect_to_bill(bill_identifier)

    return HttpResponse(status=405)


def expense(request: HttpRequest, bill_identifier: UUID, expense_pk: int | None = None) -> HttpResponse:
    bill_instance = get_object_or_404(Bill.objects, identifier=bill_identifier)
    expense_instance = (
        # error[missing-attribute]: Object of type `Bill` has no attribute `expenses`
        get_object_or_404(bill_instance.expenses, pk=expense_pk) if expense_pk else Expense(bill=bill_instance)  # ty:ignore[missing-attribute]
    )

    if request.method == "GET":
        return HttpResponse(components.expense_page(request, expense_instance))

    if request.method == "DELETE":
        if not expense_instance.pk:
            return HttpResponse(status=400)

        expense_instance.delete()

        return _hx_redirect_to_bill(bill_identifier)

    if request.method == "POST":
        form = ExpenseForm(request.POST or None, instance=expense_instance)
        if form.is_valid():
            form.save()
            return _hx_redirect_to_bill(bill_identifier)

        return HttpResponse(status=400)

    return HttpResponse(status=405)


def settle(request: HttpRequest, bill_identifier: UUID) -> HttpResponse:
    bill_instance = get_object_or_404(Bill.objects, identifier=bill_identifier)
    today = _today()

    if request.method == "GET":
        spendors: set[str] = set()
        unsettled_amount = Decimal(0)

        # error[missing-attribute]: Object of type `Bill` has no attribute `expenses`
        for expense in bill_instance.expenses.filter(settled_at__gt=today).order_by("-spent_at"):  # ty:ignore[missing-attribute]
            if expense.paid_by:
                spendors.add(expense.paid_by)
            unsettled_amount += expense.amount

        try:
            split_by = int(request.GET.get("split_by", len(spendors)))
        except ValueError:
            return HttpResponse(status=400)

        return HttpResponse(components.settle_page(request, bill_instance, unsettled_amount, max(2, split_by)))

    if request.method == "POST":
        # error[missing-attribute]: Object of type `Bill` has no attribute `expenses`
        bill_instance.expenses.filter(settled_at__gte=today).update(settled_at=today)  # ty:ignore[missing-attribute]
        return _hx_redirect_to_bill(bill_identifier)

    return HttpResponse(status=405)
