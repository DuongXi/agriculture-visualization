# Synthetic acceptance fixtures

These invented province codes, names, calendars, areas, production, coordinates,
and weather events test the technical pipeline. They are not Vietnamese
statistics, real crop calendars, NASA observations, hazard evidence, or training
labels. Do not use them to answer U1–U5 or claim forecast performance.

The fixture production is 6,000 t from 1,000 ha and 4,000 t from 800 ha.
Expected regional yields are 6 and 5 t/ha; overall weighted yield is 50/9 t/ha.
The verifier emits four weather events with deterministic IDs per verification
run, checks replay deduplication, and supplies one invalid event for quarantine.
