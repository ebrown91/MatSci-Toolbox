'''from pycalphad import Database, equilibrium, variables as v

dbf = Database(r"Materials\Lib\site-packages\pycalphad\tests\databases\pbsn.tdb")
print("Phases in database:", list(dbf.phases.keys()))

eq = equilibrium(
    dbf, ["PB", "SN", "VA"], list(dbf.phases.keys()),
    {v.N: 1, v.P: 101325, v.T: 300, v.X("SN"): 0.02}
)
print(eq.Phase.values.squeeze())
print(eq.NP.values.squeeze())
'''
################# resolving phase issues for pbsn diagram : only liquid is currently showing
"""from pycalphad import Database
from matsci_core.phase_diagrams import calphad

dbf = Database(r"Materials\Lib\site-packages\pycalphad\tests\databases\pbsn.tdb")

# Test 1: explicit phase list instead of phases=None
zpf_regions = calphad.compute_zpf_regions(
    dbf, ("PB", "SN"), phases=["LIQUID", "FCC_A1", "BCT_A5"], temperature_range=(250, 400)
)
print("Test 1 - explicit phases:")
for region in zpf_regions:
    print(" ", region.phases)

from pycalphad import Database
from matsci_core.phase_diagrams import calphad

dbf = Database(r"Materials\Lib\site-packages\pycalphad\tests\databases\pbsn.tdb")

zpf_regions = calphad.compute_zpf_regions(
    dbf, ("PB", "SN"), phases=["LIQUID", "FCC_A1", "BCT_A5"],
    temperature_range=(250, 400), composition_step=0.005,
)
print("Test 2 - finer composition_step:")
for region in zpf_regions:
    print(" ", region.phases)"""

from pycalphad import Database
from matsci_core.phase_diagrams import calphad

dbf = Database(r"Materials\Lib\site-packages\pycalphad\tests\databases\pbsn.tdb")
'''
zpf_regions = calphad.compute_zpf_regions(
    dbf, ("PB", "SN", "VA"), phases=["LIQUID", "FCC_A1", "BCT_A5"],
    temperature_range=(250, 400), composition_step=0.02,
)
print("Test 3 - VA included in components:")
for region in zpf_regions:
    print(" ", region.phases)
'''
zpf_regions = calphad.compute_zpf_regions(
    dbf, ("PB", "SN", "VA"), phases=["LIQUID", "FCC_A1", "BCT_A5"],
    temperature_range=(250, 600), composition_step=0.02,
)
print("Test 4 - wider temp range, VA included:")
for region in zpf_regions:
    print(" ", region.phases)