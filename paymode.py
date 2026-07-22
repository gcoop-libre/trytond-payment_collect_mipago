# This file is part of the payment_collect_mipago module for Tryton.
# The COPYRIGHT file at the top level of this repository contains
# the full copyright notices and license terms.

import unicodedata
from decimal import Decimal

from trytond.pool import PoolMeta, Pool
from trytond.report import Report

from .exceptions import DateNotValid


# def justify(string, size):
#     return string[:size].ljust(size)
#
#
#
#
# def format_integer(n, size=8):
#     return ('%d' % n).rjust(size, '0')
#
#
# def format_percentage(n, size=5):
#     return ('{0:.2f}'.format(n)).replace('.', '').rjust(size, '0')
#

class PayModeReport(Report):
    'PayModeReport'

    @classmethod
    def get_context(cls, records, header, data):

        def format_decimal(amount):
            return amount.to_eng_string()

        def format_date(date):
            try:
                date_ = date.strftime('%Y-%m-%d')
            except Exception:
                raise DateNotValid('Fecha inválida')
            return date_

        def strip_accents(s):
            return ''.join(c for c in unicodedata.normalize('NFD', s)
                if unicodedata.category(c) != 'Mn')

        context = super().get_context(records, header, data)

        context['strip_accents'] = strip_accents
        context['format_decimal'] = format_decimal
        context['format_date'] = format_date
        return context


class CustomerReport(PayModeReport):
    __name__ = 'mipago.customer.report'


class CustomerPayModeReport(PayModeReport):
    __name__ = 'mipago.customer_paymode.report'


class TransactionReport(PayModeReport):
    __name__ = 'mipago.transaction.report'


class PayMode(metaclass=PoolMeta):
    __name__ = 'payment.paymode'

    @property
    def origin_name(self):
        pool = Pool()
        PayModeMiPago = pool.get('payment.paymode.mipago')
        name = super().origin_name
        if isinstance(self.origin, PayModeMiPago):
            name = self.origin.paymode.rec_name
        return name

    @classmethod
    def _get_origin(cls):
        models = super()._get_origin()
        models.append('payment.paymode.mipago')
        return models
