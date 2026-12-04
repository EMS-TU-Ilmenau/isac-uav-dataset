[![DOI](https://zenodo.org/badge/686893926.svg)](https://zenodo.org/badge/latestdoi/686893926)

# ISAC UAV Dataset

A full, interactive documentation for the dataset is available [here](https://ems-tu-ilmenau.github.io/isac-uav-dataset-docs/)!

## Download the dataset

Download the ISAC UAV Dataset's `refodat_derivate_00000109.torrent`
descriptor from REFODAT and save it in this directory. Install the
dependencies and start the downloader:

```bash
python -m pip install -r requirements.txt
python downloader.py
```

Use the arrow keys to move, Space to select scenarios, and Enter to start.
The downloader fetches the selected scenario archives via BitTorrent,
extracts the HDF5 files, and verifies them against `scenarios.checksum`.

Use `--torrent PATH` if the descriptor is saved elsewhere. For scripted
downloads, use `--scenario 0to1_H15_V5` for one scenario or `--all` for
the full dataset. Use `--output-dir PATH` to choose where to save the files.

## License
This dataset (and all remote files associated with it) is licensed under the [Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International](https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode) License.

To use this dataset and/or scripts or any modified part of them, cite:
```tex
@INPROCEEDINGS{10133118,
  author={Beuster, Julia and Andrich, Carsten and Döbereiner, Michael and Schieler, Steffen and Engelhardt, Maximilian and Schneider, Christian and Thomä, Reiner},
  booktitle={2023 17th European Conference on Antennas and Propagation (EuCAP)}, 
  title={Measurement Testbed for Radar and Emitter Localization of UAV at 3.75 GHz}, 
  year={2023},
  pages={1-5},
  doi={10.23919/EuCAP57121.2023.10133118}
}
```

The paper is available on [IEEEXplore](https://ieeexplore.ieee.org/document/10133118) and [Arxiv](https://arxiv.org/abs/2210.07168).
Please make sure to cite the IEEEXplore paper if you use the dataset for your publication.
