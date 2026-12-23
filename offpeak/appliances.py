"""Typical appliance usage. These are rough estimates; every model differs,
so users can override the energy and run time."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Appliance:
    name: str
    kwh: float    # energy used per run
    hours: float  # how long one run takes
    runs_per_week: int = 3  # a guess, used only for the yearly estimate in the web app


APPLIANCES = {
    "washing-machine": Appliance("Washing machine", kwh=0.9, hours=2.0, runs_per_week=3),
    "dishwasher": Appliance("Dishwasher", kwh=1.1, hours=2.0, runs_per_week=5),
    "tumble-dryer": Appliance("Tumble dryer", kwh=2.5, hours=1.5, runs_per_week=2),
    "ev": Appliance("Electric car (3 hours at 7 kW)", kwh=21.0, hours=3.0, runs_per_week=3),
}
