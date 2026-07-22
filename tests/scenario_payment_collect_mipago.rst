===============================
Payment Collect MiPago Scenario
===============================

Imports::

    >>> import datetime
    >>> import io
    >>> from dateutil.relativedelta import relativedelta
    >>> from decimal import Decimal
    >>> from operator import attrgetter
    >>> from proteus import Model, Wizard, Report
    >>> from trytond.tests.tools import activate_modules
    >>> from trytond.tools import file_open
    >>> from trytond.modules.company.tests.tools import create_company, \
    ...     get_company
    >>> from trytond.modules.currency.tests.tools import get_currency
    >>> from trytond.modules.account.tests.tools import create_fiscalyear, \
    ...     create_chart, get_accounts, create_tax, create_tax_code
    >>> from trytond.modules.account_invoice.tests.tools import \
    ...     set_fiscalyear_invoice_sequences
    >>> from trytond.modules.account_invoice_ar.tests.tools import \
    ...     create_pos, get_invoice_types, get_pos, get_tax_group, get_wsfev1
    >>> from trytond.modules.party_ar.tests.tools import set_afip_certs
    >>> today = datetime.date.today()

Install payment_collect_mipago::

    >>> config = activate_modules('payment_collect_mipago')

Create company::

    >>> currency = get_currency('ARS')
    >>> currency.afip_code = 'PES'
    >>> currency.save()
    >>> _ = create_company(currency=currency)
    >>> company = get_company()
    >>> tax_identifier = company.party.identifiers.new()
    >>> tax_identifier.type = 'ar_vat'
    >>> tax_identifier.code = '30710158254' # gcoop CUIT
    >>> company.party.iva_condition = 'responsable_inscripto'
    >>> company.party.save()

Configure company timezone::

    >>> company.timezone = 'America/Argentina/Buenos_Aires'
    >>> company.save()

Create fiscal year::

    >>> fiscalyear = set_fiscalyear_invoice_sequences(
    ...     create_fiscalyear(company, datetime.date(2021, 1, 1)))
    >>> fiscalyear.click('create_period')
    >>> period = fiscalyear.periods[0]
    >>> period_ids = [p.id for p in fiscalyear.periods]

Create chart of accounts::

    >>> _ = create_chart(company)
    >>> accounts = get_accounts(company)
    >>> receivable = accounts['receivable']
    >>> revenue = accounts['revenue']
    >>> expense = accounts['expense']
    >>> account_tax = accounts['tax']
    >>> account_cash = accounts['cash']

Create point of sale::

    >>> _ = create_pos(company, type='manual', number=4000, ws='wsfe')
    >>> pos = get_pos(type='manual', number=4000)
    >>> invoice_types = get_invoice_types(pos=pos)

Create taxes::

    >>> tax_group = get_tax_group('IVA', 'sale', 'gravado')

Create tax::

    >>> TaxCode = Model.get('account.tax.code')
    >>> tax = create_tax(Decimal('.10'))
    >>> tax.iva_code = '4'
    >>> tax.group = tax_group
    >>> tax.save()
    >>> invoice_base_code = create_tax_code(tax, 'base', 'invoice')
    >>> invoice_base_code.save()
    >>> invoice_tax_code = create_tax_code(tax, 'tax', 'invoice')
    >>> invoice_tax_code.save()
    >>> credit_note_base_code = create_tax_code(tax, 'base', 'credit')
    >>> credit_note_base_code.save()
    >>> credit_note_tax_code = create_tax_code(tax, 'tax', 'credit')
    >>> credit_note_tax_code.save()

Create payment method::

    >>> Journal = Model.get('account.journal')
    >>> PaymentMethod = Model.get('account.invoice.payment.method')
    >>> Sequence = Model.get('ir.sequence')
    >>> journal_cash, = Journal.find([('type', '=', 'cash')])
    >>> payment_method = PaymentMethod()
    >>> payment_method.name = 'Payment Method MiPago'
    >>> payment_method.journal = journal_cash
    >>> payment_method.credit_account = account_cash
    >>> payment_method.debit_account = account_cash
    >>> payment_method.save()

Create Write Off method::

    >>> WriteOff = Model.get('account.move.reconcile.write_off')
    >>> journal_writeoff = Journal(name='Write-Off', type='write-off')
    >>> journal_writeoff.save()
    >>> writeoff_method = WriteOff()
    >>> writeoff_method.name = 'Rate loss'
    >>> writeoff_method.journal = journal_writeoff
    >>> writeoff_method.credit_account = expense
    >>> writeoff_method.debit_account = expense
    >>> writeoff_method.save()

Create party customer::

    >>> Party = Model.get('party.party')
    >>> customer = Party(name='Customer')
    >>> customer.iva_condition='consumidor_final'
    >>> customer.vat_number='33333333339'
    >>> customer.code='678'
    >>> customer.save()
    >>> address, = customer.addresses
    >>> address.street = "La Pampa, 1456"
    >>> address.city = "City"
    >>> address.save()
    >>> identifier = customer.identifiers.new(type='mipago')
    >>> identifier.code = "customer@gcoop.coop"
    >>> customer.save()

Create a bank::

    >>> Party = Model.get('party.party')
    >>> bank_party = Party(name='Bank Party')
    >>> bank_party.iva_condition='consumidor_final'
    >>> bank_party.vat_number='33333333339'
    >>> bank_party.save()
    >>> Bank = Model.get('bank')
    >>> bank = Bank()
    >>> bank.party = bank_party
    >>> bank.bcra_code = '285'
    >>> bank.save()

Create bank account::

    >>> Account = Model.get('bank.account')
    >>> Number = Model.get('bank.account.number')

    >>> account = Account()
    >>> account.bank = bank
    >>> account.journal = journal_cash
    >>> account.credit_account = account_cash 
    >>> account.debit_account = account_cash
    >>> account.owners.append(customer)
    >>> number = Number()
    >>> number.type = 'cbu'
    >>> number.number = '2850590940090418135201'
    >>> account.numbers.append(number)
    >>> account.save()
    >>> cbu_number, = account.numbers
    >>> cbu_number.number_compact
    '2850590940090418135201'

Create paymode method::

    >>> Paymode = Model.get('payment.paymode')
    >>> paymode = Paymode()
    >>> paymode.party = customer
    >>> paymode.type = 'payment.paymode.mipago'
    >>> paymode.cbu_number = cbu_number.number_compact
    >>> paymode.bank_account = account
    >>> paymode.save()
    >>> customer.customer_paymode = paymode
    >>> customer.save()

Create account category::

    >>> ProductCategory = Model.get('product.category')
    >>> account_category = ProductCategory(name="Account Category")
    >>> account_category.accounting = True
    >>> account_category.account_expense = expense
    >>> account_category.account_revenue = revenue
    >>> account_category.customer_taxes.append(tax)
    >>> account_category.save()

Create product::

    >>> ProductUom = Model.get('product.uom')
    >>> unit, = ProductUom.find([('name', '=', 'Unit')])
    >>> ProductTemplate = Model.get('product.template')
    >>> template = ProductTemplate()
    >>> template.name = 'product'
    >>> template.default_uom = unit
    >>> template.type = 'service'
    >>> template.list_price = Decimal('40')
    >>> template.account_category = account_category
    >>> template.save()
    >>> product, = template.products

Create invoices::

    >>> Invoice = Model.get('account.invoice')
    >>> InvoiceLine = Model.get('account.invoice.line')
    >>> invoice = Invoice(type='out')
    >>> invoice.party = customer
    >>> invoice.pos = pos
    >>> invoice.invoice_date = period.start_date
    >>> invoice.paymode = paymode
    >>> line = InvoiceLine()
    >>> invoice.lines.append(line)
    >>> line.product = product
    >>> line.quantity = 5
    >>> line.unit_price = Decimal('40')
    >>> invoice.pyafipws_concept = '1'
    >>> invoice.click('post')
    >>> invoice.total_amount
    Decimal('220.00')
    >>> invoice1 = Invoice(type='out')
    >>> invoice1.party = customer
    >>> invoice1.pos = pos
    >>> invoice1.invoice_date = period.start_date
    >>> invoice1.paymode = paymode
    >>> line = InvoiceLine()
    >>> invoice1.lines.append(line)
    >>> line.product = product
    >>> line.quantity = 5
    >>> line.unit_price = Decimal('20')
    >>> invoice1.pyafipws_concept = '1'
    >>> invoice1.click('post')
    >>> invoice1.total_amount
    Decimal('110.00')

Configure mipago collect::

    >>> CollectConfig = Model.get('payment_collect.configuration')
    >>> collect_config = CollectConfig(1)
    >>> collect_config.payment_method = payment_method
    >>> collect_config.payment_method_mipago = payment_method
    >>> collect_config.mipago_company_code = '98765432112'  # No parece necesitar.
    >>> collect_config.save()

Execute Reports::

    >>> mipago_customer = Report('mipago.customer.report')
    >>> ext, content, _, name = mipago_customer.execute([customer])
    >>> ext 
    'txt'
    >>> content
    '"Correo Electrónico",Nombre,Identificador,CUIT,telefono\n"customer@gcoop.coop","Customer",678,33333333339,\n'
    >>> name
    'MiPago Customer Report-Customer'

    >>> mipago_customer_paymode = Report('mipago.customer_paymode.report')
    >>> ext, content, _, name = mipago_customer_paymode.execute([customer])
    >>> ext 
    'txt'
    >>> content
    'Cliente,CBU\ncustomer@gcoop.coop,2850590940090418135201\n'
    >>> name
    'MiPago Customer Paymode Report-Customer'

    >>> mipago_transcation = Report('mipago.transaction.report')
    >>> ext, content, _, name = mipago_transcation.execute([invoice, invoice1])
    >>> ext 
    'txt'
    >>> content
    'Cliente,Titulo,Descripción,Importe,"Fecha vencimiento","Importe 2do vencimiento","Fecha 2do vencimiento"\ncustomer@gcoop.coop,86001,,220.00,2020-07-01,,\ncustomer@gcoop.coop,86002,,110.00,2020-07-01,,\n'

Generate MiPago collect::

    >>> Period = Model.get('account.period')
    >>> payment_collect = Wizard('payment.collect.send')
    >>> payment_collect.form.csv_format = False
    >>> # payment_collect.form.periods.append(Period(period.id))
    >>> payment_collect.form.expiration_date = datetime.date(2019, 12, 31)
    >>> payment_collect.form.paymode_type = 'payment.paymode.mipago'
    >>> fecha = datetime.date(2019, 12, 1)
    >>> context = {
    ...     'company': company.id,
    ...     'date': period.end_date,
    ...     }
    >>> with config.set_context(context):
    ...     payment_collect.execute('generate_collect')
    >>> collect, = payment_collect.actions[0]
    >>> collect.cantidad_registros == 2
    True
    >>> attachment = collect.attachments[1]
    >>> collect.monto_total
    Decimal('330.00')
    >>> # with file_open('payment_collect_mipago/tests/DEBITOS.csv', 'rb') as f:
    # ...     attachment.data == f.read()
    # True

Return MiPago collect::

    >>> Invoice = Model.get('account.invoice')
    >>> with file_open('payment_collect_mipago/tests/transactions_return.csv', 'rb') as f:
    ...     return_file = f.read()
    >>> Attachment = Model.get('ir.attachment')
    >>> payment_collect = Wizard('payment.collect.return')
    >>> payment_collect.form.paymode_type = 'payment.paymode.mipago'
    >>> payment_collect.form.return_file = return_file
    >>> payment_collect.execute('return_collect')
    >>> collect, = payment_collect.actions[0]
    >>> collect.click('post_invoices')
    >>> collect.reload()
    >>> collect.state
    'confirmed'
    >>> collect.click('pay_invoices')
    >>> collect.reload()
    >>> collect.state
    'paid'
    >>> invoices = Invoice.find()
    >>> invoices = Invoice.find([('party.name', '=', 'Customer')])
    >>> len(invoices)
    2
    >>> invoice = invoices[0]
    >>> invoice.reload()
    >>> invoice.total_amount
    Decimal('330.00')
    >>> invoice.state
    'paid'
