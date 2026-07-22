# The COPYRIGHT file at the top level of this repository contains
# the full copyright notices and license terms.

from trytond.exceptions import UserError
from trytond.i18n import gettext
from trytond.model import fields
from trytond.pool import PoolMeta, Pool


class Configuration(metaclass=PoolMeta):
    __name__ = 'party.configuration'

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls.identifier_types.selection += [('mipago', 'MiPago')]


class Party(metaclass=PoolMeta):
    __name__ = 'party.party'
    mipago_identifier_used = fields.Function(fields.Char(
        'MiPago Identifier Used'), 'get_mipago_identifier_used',
        searcher='search_mipago_identifier_code',
        setter='set_mipago_identifier_used')

    def get_mipago_identifier_used(self, name):
        for identifier in self.identifiers:
            if identifier.type == 'mipago':
                return identifier.code

    @classmethod
    def search_mipago_identifier_code(cls, name, clause):
        return [
            ('identifiers.code',) + tuple(clause[1:]),
            ]

    @classmethod
    def set_mipago_identifier_used(cls, partys, name, value):
        party_id = partys[0].id
        PartyIdentifier = Pool().get('party.identifier')
        identifiers = PartyIdentifier.search([
            ('party', 'in', partys),
            ('type', '=', 'mipago'),
            ])
        PartyIdentifier.delete(identifiers)
        if not value:
            return
        PartyIdentifier.create([{
            'code': value.strip(),
            'type': 'mipago',
            'party': party_id,
            }])

    @classmethod
    def copy(cls, parties, default=None):
        if default is None:
            default = {}
        else:
            default = default.copy()
        default['identifiers'] = None
        return super().copy(parties, default=default)


class PartyIdentifier(metaclass=PoolMeta):
    __name__ = 'party.identifier'

    @fields.depends('code', 'type')
    def pre_validate(self):
        super().pre_validate()
        self.check_unique_mipago()

    def check_unique_mipago(self):
        if self.type == 'mipago' and self.code:
            if self.search_count([
                    ('code', '=', self.code),
                    ('type', '=', 'mipago'),
                    ('party', '!=', self.party),
                    ('party.active', '=', True),
                    ]) > 0:
                raise UserError(gettext(
                    'payment_collect_mipago.msg_unique_mipago',
                    code=self.code))
