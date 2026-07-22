# This file is part of the payment_collect_cabal module for Tryton.
# The COPYRIGHT file at the top level of this repository contains
# the full copyright notices and license terms.
import csv
import datetime
import io
import unicodedata
import logging
from decimal import Decimal

from trytond.bus import notify
from trytond.model import ModelStorage, Model
from trytond.pool import Pool, PoolMeta
from trytond.transaction import Transaction
from trytond.exceptions import UserError
from trytond.i18n import gettext
from trytond.modules.payment_collect.payments import PaymentMixIn

logger = logging.getLogger(__name__)

RETORNOS_MIPAGO = {
    'Pagado': 'Pagado',
}

_EOL = '\r\n'
_SEPARATOR = ','


class PayModeMiPago(PaymentMixIn, Model):
    'Pay Mode MiPago'
    __name__ = 'payment.paymode.mipago'


    @classmethod
    def generate_collect(cls, start):
        """
        Se deben exportar 3 archivos.
        - clientes.csv
        - solicitudes-debito.csv
        - operaciones.csv
        """
        logger.info("generate_collect: mipago")
        pool = Pool()
        Configuration = pool.get('payment_collect.configuration')
        Company = pool.get('company.company')
        Invoice = pool.get('account.invoice')
        Currency = pool.get('currency.currency')
        Attachment = pool.get('ir.attachment')
        Collect = pool.get('payment.collect')
        Party = pool.get('party.party')

        config = Configuration(1)
        if config.mipago_company_code:
            company_code = config.mipago_company_code
        else:
            raise UserError(gettext(
                'payment_collect_mipago.msg_missing_company_code'))
        company = Company(Transaction().context.get('company'))
        today = (Transaction().context.get('date') or
            pool.get('ir.date').today())

        collect = Collect(
            type='send',
            paymode_type=cls.__name__,
            monto_total = Decimal('0'),
            cantidad_registros = 0,
        )

        format_number = cls.get_format_number()

        # domain = cls.get_domain(start.periods)
        if start.periods:
            domain = cls.get_domain(start.periods)
        else:
            domain = cls.get_domain()
        domain.append(('paymode.type', '=', start.paymode_type))
        order = cls.get_order()
        invoices = Invoice.search(domain, order=order)

        customers, paymodes = cls.get_padron(start)
        transactions = cls.get_transactions(invoices)
        collect.cantidad_registros = len(invoices)
        collect.monto_total = sum([i.total_amount for i in invoices])
        collect.periods = start.periods
        collect.save()

        # Add customers attachment
        attachment = Attachment()
        attachment.name = 'customers.csv'
        attachment.resource = collect
        attachment.data = customers.encode('utf8')
        attachment.save()

        # Add customers paymode attachment
        attachment = Attachment()
        attachment.name = 'paymodes.csv'
        attachment.resource = collect
        attachment.data = paymodes.encode('utf8')
        attachment.save()

        # Add transcations attachment
        attachment = Attachment()
        attachment.name = 'transactions.csv'
        attachment.resource = collect
        attachment.data = transactions.encode('utf8')
        attachment.save()

        return [collect]

    @classmethod
    def get_transactions(cls, invoices):

        pool = Pool()
        Report = pool.get('mipago.transaction.report', type='report')
        data = {'model': 'account.invoice'}
        _, transactions, _, _ = Report.execute(invoices, data)

        return transactions

    @classmethod
    def get_padron(cls, start):
        pool = Pool()
        Invoice = pool.get('account.invoice')
        Party = pool.get('party.party')
        Report = pool.get('mipago.customer.report', type='report')

        if start.periods:
            domain = cls.get_domain(start.periods)
        else:
            domain = cls.get_domain()
        domain.append(('paymode.type', '=', cls.__name__))
        order = cls.get_order()
        invoices = Invoice.search(domain, order=order)

        parties = []
        for invoice in invoices:
            if invoice.party not in parties:
                parties.append(invoice.party)

        data = {'model': 'party.party'}
        _, customers, _, _ = Report.execute(parties, data)

        Report = pool.get('mipago.customer_paymode.report', type='report')
        _, paymodes, _, _ = Report.execute(parties, data)

        return customers, paymodes

    @classmethod
    def return_collect(cls, start):

        def format_decimal(amount):
            if amount:
                return Decimal(amount)
            return Decimal('0.0')

        def format_date(date_str):
            try:
                return datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                return Pool().get('ir.date').today()

        def strip_accents(s):
            return ''.join(c for c in unicodedata.normalize('NFD', s)
                if unicodedata.category(c) != 'Mn')

        logger.info("return_collect: mipago")
        # super().return_collect(start, RETORNOS_MIPAGO)
        pool = Pool()
        Configuration = pool.get('payment_collect.configuration')
        Invoice = pool.get('account.invoice')
        Collect = pool.get('payment.collect')
        Attachment = pool.get('ir.attachment')
        CollectTransaction = pool.get('payment.collect.transaction')
        today = pool.get('ir.date').today()

        cls.validate_return_file(start.return_file)

        collect = Collect(
            type='return',
            paymode_type=cls.__name__,
            monto_total = Decimal('0'),
            cantidad_registros = 0,
        )
        collect.save()

        config = Configuration(1)
        payment_method = config.payment_method
        if config.payment_method_mipago:
            payment_method = config.payment_method_mipago

        if start.periods:
            domain = cls.get_domain(start.periods)
        else:
            domain = cls.get_domain()

        domain.append(('paymode.type', '=', cls.__name__))
        order = cls.get_order()

        invoices = []
        data = io.StringIO(start.return_file.decode('utf8'))
        reader = csv.DictReader(data, delimiter=_SEPARATOR)

        for row in reader:
            mipago_customer_identifier = row.get('CORREO ELECTRONICO CLIENTE', '')
            mipago_nro_operacion = row.get('NRO. OPERACION', '')
            mipago_estado = row.get('ESTADO', '')
            try:
                mipago_tryton_identifier = int(row.get('TITULO DEL COBRO'))
            except ValueError:
                mipago_tryton_identifier = 0
            mipago_fecha_pago = row.get('FECHA DE PAGO', '')
            mipago_fecha_pago_formated = format_date(mipago_fecha_pago)
            mipago_importe_pago = row.get('IMPORTE DE PAGO', '')
            mipago_importe_decimal = format_decimal(mipago_importe_pago)

            invoice_domain = cls.get_invoice_domain(mipago_customer_identifier,
                mipago_tryton_identifier)
            invoices = Invoice.search(domain + invoice_domain,
                order=order, limit=1)

            if not invoices:
                notify(f'La operacion {mipago_nro_operacion} de MiPago no fue encontrada en sistema', 3)
                continue

            if mipago_estado == 'Pagada':
                collect_result = 'A'
                collect_message = 'Movimiento Aceptado'
            else:
                collect_result = 'R'
                collect_message = 'Movimiento Rechazado'

            transaction = cls.message_invoice(invoices, collect_result,
                collect_message, mipago_importe_decimal, mipago_fecha_pago_formated,
                payment_method=payment_method)
            transaction.collect = collect
            transaction.save()

        filename = "%s-%s-%s" % (start.paymode_type, collect.type, today)

        # Add customers attachment
        attachment = Attachment()
        attachment.name = filename
        attachment.resource = collect
        attachment.data = start.return_file
        attachment.save()

        notify(f'Se procesaron {len(invoices)} operaciones', 3)
        return [collect]

    @classmethod
    def validate_return_file(cls, return_file):
        if not return_file:
            raise UserError(gettext('payment_collect.msg_return_file_empty'))

    @classmethod
    def get_invoice_domain(cls, customer_identifier, invoice_id):
        domain = [
            ('id', '=', invoice_id),
            ('party.mipago_identifier_used', '=', customer_identifier),
        ]
        return domain

    @classmethod
    def add_credit_mipago(cls, invoice, amount, payment_method):
        pool = Pool()
        Move = pool.get('account.move')
        Period = pool.get('account.period')
        Date = pool.get('ir.date')

        today = Date.today()

        move = Move()
        move.period = Period.find(invoice.company, date=today)
        move.journal = payment_method.journal
        move.date = today

        line = move.lines.new()
        line.account = payment_method.debit_account
        line.debit = abs(amount)

        line = move.lines.new()
        line.account = invoice.account
        line.credit = abs(amount)
        line.party = invoice.party
        move.save()
