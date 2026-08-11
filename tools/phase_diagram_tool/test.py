from matsci_core.phase_diagrams import calphad
dbf = calphad.load_database("Materials/Lib/site-packages/pycalphad/tests/databases/alzn_mey.tdb")
print(dbf.elements)
print(type(dbf.elements))