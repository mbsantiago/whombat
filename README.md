# Whombat

![GitHub License](https://img.shields.io/github/license/mbsantiago/whombat)
![Python Version from PEP 621 TOML](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fmbsantiago%2Fwhombat%2Fdev%2Fback%2Fpyproject.toml)
![Static Badge](https://img.shields.io/badge/formatting-black-black)
[![codecov](https://codecov.io/gh/mbsantiago/whombat/graph/badge.svg?token=WMzUfSXIyL)](https://codecov.io/gh/mbsantiago/whombat)
![build](https://github.com/mbsantiago/whombat/actions/workflows/bundle.yml/badge.svg)
![lint](https://github.com/mbsantiago/whombat/actions/workflows/lint.yml/badge.svg)
![docs](https://github.com/mbsantiago/whombat/actions/workflows/docs.yml/badge.svg)
![tests](https://github.com/mbsantiago/whombat/actions/workflows/test.yml/badge.svg)
[![DOI](https://zenodo.org/badge/682458553.svg)](https://zenodo.org/doi/10.5281/zenodo.10604169)

**Whombat** is an open-source, web-based audio annotation tool designed to streamline audio data labeling and annotation, with a particular focus on supporting machine learning model development.

## Installation

Visit the [Releases](https://github.com/mbsantiago/whombat/releases) section on GitHub to download the bundled version compatible with your operating system.

If you prefer installing Whombat via Python, run the command

```bash
pip install whombat
```

For detailed installation instructions, refer to the [Installation](https://mbsantiago.github.io/whombat/user_guide/installation/) section of the documentation.

## Usage

To run whombat either click on the bundled executable or run

```bash
python -m whombat
```

We have prepared a [User Guide](https://mbsantiago.github.io/whombat/user_guide/) to accompany you in your annotation work.
There you will be able to see all the features provided by Whombat, as well as clear instructions on how to use them.

## Contribution

As a open source project we are incredibly excited for having contributions from the community.
Head over to the [Contributions](https://mbsantiago.github.io/whombat/CONTRIBUTING/) section of the documentation to see how you can contribute.

## Development

This repository contains two apps:

- `back/`: the Python backend, managed with `uv`
- `front/`: the Next.js frontend, managed with `pnpm`

Common development tasks are available from the repository root with `just`.

Install all development dependencies:

```bash
just install
```

Run the backend and frontend in development mode:

```bash
just dev
```

Run the main checks for both apps:

```bash
just check
```

Useful commands:

```bash
just dev-back
just dev-front
just docs
just storybook
```

## Citation

If you want to use Whombat for your research, please cite as:

> Balvanera, S. M., Mac Aodha, O., Weldy, M. J., Pringle, H., Browning, E., & Jones, K. E. (2023). Whombat: An open-source annotation tool for machine learning development in bioacoustics. arXiv preprint [arXiv:2308.12688](https://arxiv.org/abs/2308.12688).

## Acknowledgements

Whombat has been developed with the generous support of the Mexican Council of the Humanities, Science and Technology (**CONAHCyT**; Award Number 2020-000017-02EXTF-00334) and University College London (**UCL**).
