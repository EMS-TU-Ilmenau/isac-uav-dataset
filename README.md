<p align="center">
  <img src=".media/isac-uav-logo.svg" width="72" height="72" alt="ISAC UAV Dataset logo">
</p>

<h1 align="center">ISAC UAV Dataset</h1>

<p align="center">
  A multi-static RADAR-localization dataset for a UAV in an urban environment,<br>
  recorded by Technische Universität Ilmenau and Fraunhofer IIS.
</p>

<p align="center">
  <a href="#download-the-dataset">Get started →</a> ·
  <a href="https://ems-tu-ilmenau.github.io/isac-uav-dataset-docs/">Documentation</a>
</p>

<p align="center">
  <a href="https://doi.org/10.71758/refodat.19"><img src="https://img.shields.io/badge/DOI-10.71758%2Frefodat.19-blue" alt="REFODAT DOI: 10.71758/refodat.19"></a>
</p>

## Download the dataset

Install the dependencies and start the downloader:

```bash
python -m pip install -r requirements.txt
python downloader.py
```

Use the arrow keys to move, Space to select scenarios, and Enter to start.
The downloader gets the torrent descriptor automatically, then extracts and
verifies the HDF5 files against `scenarios.checksum`.

For scripted downloads, use `--scenario 0to1_H15_V5` for one scenario or `--all` for
the full dataset. Use `--output-dir PATH` to choose where to save the files.

See the [dataset documentation](https://ems-tu-ilmenau.github.io/isac-uav-dataset-docs/) for the measurement setup and file format.

## What changed

Previous versions of this dataset provided access to encrypted files hosted on TU Ilmenau’s infrastructure. The files are now hosted on [REFODAT](https://refodat.de/) and can be used without a password.

**You can keep using the HDF5 files you already downloaded.** The file contents and checksums are unchanged by the move. To download more scenarios, use the updated downloader, which fetches them via BitTorrent.

The original TU Ilmenau download server referenced in the previous release has been retired. Use the REFODAT download instructions above. [Release v2023.10.0](https://zenodo.org/records/8398460)

## License
This dataset (and all remote files associated with it) is licensed under the [Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International](https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode) License.

## Citation

If you use the dataset or scripts in your work, please cite the published conference paper.

J. Beuster, C. Andrich, M. Döbereiner, S. Schieler, M. Engelhardt, C. Schneider, and R. Thomä, “Measurement Testbed for Radar and Emitter Localization of UAV at 3.75 GHz,” in *2023 17th European Conference on Antennas and Propagation (EuCAP)*, 2023, pp. 1–5. [DOI](https://doi.org/10.23919/EuCAP57121.2023.10133118) · [IEEE Xplore](https://ieeexplore.ieee.org/document/10133118) · [arXiv preprint](https://arxiv.org/abs/2210.07168)

```bibtex
@inproceedings{10133118,
  author    = {Beuster, Julia and Andrich, Carsten and Döbereiner, Michael and
               Schieler, Steffen and Engelhardt, Maximilian and Schneider, Christian
               and Thomä, Reiner},
  title     = {Measurement Testbed for Radar and Emitter Localization of {UAV} at 3.75 {GHz}},
  booktitle = {2023 17th European Conference on Antennas and Propagation ({EuCAP})},
  year      = {2023},
  pages     = {1--5},
  doi       = {10.23919/EuCAP57121.2023.10133118}
}
```
