## Tachyon Communications Schema

This repository contains a toy model of a superluminal communications stack.
The goal is to demonstrate how the different moving parts of the schema fit
together rather than to provide a production-ready implementation.

The core simulation covers the following concerns:

* **Signal propagation** – models the flight time for faster-than-light
  (tachyon) transmissions between 3D coordinates.
* **Azimuthal correction** – ensures the destination vector is rotated relative
  to the source when directional adjustments are applied.
* **Linguistic interpretation** – provides a small keyword driven interpreter
  used to prioritise emergency traffic.
* **Persistence** – logs every processed signal into a SQLite database with
  structured metadata and timestamps.
* **Analytics** – computes aggregate statistics for successfully processed
  signals.

### Requirements

* Python 3.9+
* [NumPy](https://numpy.org/) – `pip install numpy`

All other dependencies come from the Python standard library.

### Usage

Run the bundled simulation directly:

```bash
python Tachyon_Comms.py
```

This will:

1. Initialise the SQLite database (`tachyon_signals3.db`).
2. Generate sample tachyon signals.
3. Apply azimuth corrections and linguistic interpretation.
4. Persist the results to the database.
5. Emit summary analytics to the log output.

The database file is created in the same directory as the script.  You can
inspect the stored data using any SQLite tooling.
