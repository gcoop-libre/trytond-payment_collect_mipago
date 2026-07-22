# This file is part of the payment_collect_mipago module for Tryton.
# The COPYRIGHT file at the top level of this repository contains
# the full copyright notices and license terms.
from decimal import Decimal

from trytond.modules.company.model import CompanyValueMixin
from trytond.model import Workflow, fields, ModelSQL, ModelView
from trytond.pool import PoolMeta, Pool
from trytond.transaction import Transaction


class CollectTransaction(metaclass=PoolMeta):
    __name__ = 'payment.collect.transaction'

    @classmethod
    def pay_invoice(cls, transaction):
        '''
        Adds a payment of amount to an invoice using the
        payment_method, date and description.
        '''
        pool = Pool()
        Currency = pool.get('currency.currency')
        Configuration = pool.get('payment_collect.configuration')
        MoveLine = pool.get('account.move.line')

        AccountVoucher = pool.get('account.voucher')
        LinePaymode = pool.get('account.voucher.line.paymode')

        invoice = transaction.invoice
        amount_to_pay = transaction.amount # amount from invoice! not amount from debit!
        payment_method = transaction.payment_method
        pay_date = transaction.pay_date
        config = Configuration(1)

        with Transaction().set_context(date=pay_date):
            amount = Currency.compute(invoice.currency,
                amount_to_pay, invoice.company.currency)

        with Transaction().set_context(date=pay_date):
            amount = Currency.compute(invoice.currency,
                amount_to_pay, invoice.company.currency)
            #amount_invoice = Currency.compute(
                #invoice.currency, amount_to_pay, invoice.currency)

        reconcile_lines, remainder = \
            invoice.get_reconcile_lines_for_amount(amount, invoice.currency)

        amount_second_currency = None
        second_currency = None
        if invoice.currency != invoice.company.currency:
            amount_second_currency = amount_to_pay
            second_currency = invoice.currency

        #if amount_invoice > invoice.amount_to_pay:
        #    lang = Lang.get()
        #    raise PayInvoiceError(
        #        gettext('account_invoice'
        #            '.msg_invoice_pay_amount_greater_amount_to_pay',
        #            invoice=invoice.rec_name,
        #            amount_to_pay=lang.currency(
        #                invoice.amount_to_pay, invoice.currency)))

        pay_payment_method = None
        if config.payment_method and payment_method is None:
            pay_payment_method = config.payment_method
        else:
            pay_payment_method = payment_method

        lines = []
        if not invoice.company.currency.is_zero(amount):
            lines = invoice.pay_invoice(amount,
                pay_payment_method, pay_date,
                invoice.number)

        if remainder:
            return
        reconcile_lines += lines
        if reconcile_lines:
            MoveLine.reconcile(reconcile_lines)


class CollectSendStart(metaclass=PoolMeta):
    __name__ = 'payment.collect.send.start'

    @property
    def origin_name(self):
        pool = Pool()
        PayModeCabal = pool.get('payment.paymode.mipago')
        name = super().origin_name
        if isinstance(self.origin, PayModeMiPago):
            name = self.origin.paymode.rec_name
        return name

    @classmethod
    def _get_origin(cls):
        models = super()._get_origin()
        models.append('payment.paymode.mipago')
        return models


class CollectReturnStart(metaclass=PoolMeta):
    __name__ = 'payment.collect.return.start'

    @property
    def origin_name(self):
        pool = Pool()
        PayModeCabal = pool.get('payment.paymode.mipago')
        name = super().origin_name
        if isinstance(self.origin, PayModeMiPago):
            name = self.origin.paymode.rec_name
        return name

    @classmethod
    def _get_origin(cls):
        models = super()._get_origin()
        models.append('payment.paymode.mipago')
        return models

    @classmethod
    def _paymode_types(cls):
        types = super()._paymode_types()
        return types
