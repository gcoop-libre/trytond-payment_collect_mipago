# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.

from trytond.tests.test_tryton import ModuleTestCase


class PaymentCollectMipagoTestCase(ModuleTestCase):
    'Test Payment Collect Mipago module'
    module = 'payment_collect_mipago'


del ModuleTestCase
