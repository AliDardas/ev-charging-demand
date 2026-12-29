# EV charging demand demo

Run `streamlit run demo/dashboard.py` from the repository root with Python 3.12 and the packages in `demo/requirements.txt`. The dashboard uses the fitted Ridge pipeline directly. The Docker setup in the parent directory runs separately.

Daily session totals were derived from the [Norwegian EV charging dataset](https://doi.org/10.5281/zenodo.12730566). Days without recorded starts between the first and last observations count as zero. No user or session identifiers are included.
