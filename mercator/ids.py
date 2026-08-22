from enum import IntEnum
from typing import NewType

AgentId = NewType("AgentId", int)
FirmId = NewType("FirmId", int)
HouseholdId = NewType("HouseholdId", int)
BookId = NewType("BookId", int)
ClaimId = NewType("ClaimId", int)
OrderId = NewType("OrderId", int)

class Country(IntEnum):
    FERRUM = 0
    VERDANIA = 1
    PETRARCH = 2
    KAIGO = 3
    MARISOL = 4

class Good(IntEnum):
    GRAIN = 0
    ORE = 1
    FUEL = 2
    METAL = 3
    PARTS = 4

class Service(IntEnum):
    HAULAGE = 0
    REFINING = 1
    MAINTENANCE = 2
    FINANCE = 3
    TRAINING = 4

N_COUNTRIES = len(Country)
N_GOODS = len(Good)
N_SERVICES = len(Service)
