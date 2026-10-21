#!/bin/bash
# Build the FUSE version used in the paper.
#
# FUSE source: tag kgecsi-paper-v1 of https://github.com/Neharika-B/fuse,
# which is branch FUSE_KGECOMP of https://github.com/CyrilThebault/fuse
# (commit e6e23a4) plus one commit (see paper/README.md).
#
# Usage:
#   ./build_fuse.sh [install_dir]          (default: ./fuse_kgecomp)
#
# Requirements: git, gfortran, NetCDF-C, NetCDF-Fortran and HDF5.
# The library locations are taken from nc-config / nf-config, or from the
# environment variables NETCDF_C_DIR, NETCDF_FORTRAN_DIR and HDF5_DIR
# (each the folder that contains lib/ and include/). Inside the conda
# environment of paper/environment.yml, HDF5_DIR is set automatically.
#
# The compiler prints warnings about FUSE's older Fortran code; they are
# normal.
#
# Result: <install_dir>/bin/fuse.exe

set -euo pipefail

FUSE_REPO="${FUSE_REPO:-https://github.com/Neharika-B/fuse.git}"
FUSE_TAG=kgecsi-paper-v1
TARGET="${1:-fuse_kgecomp}"
if [ -e "$TARGET" ]; then
    echo "$TARGET already exists. Delete it or give another folder: ./build_fuse.sh <folder>" >&2
    exit 1
fi
# absolute path of the install folder (works on Linux and macOS)
INSTALL_DIR="$(cd "$(dirname "$TARGET")" && pwd)/$(basename "$TARGET")"

NETCDF_C_DIR="${NETCDF_C_DIR:-$(nc-config --prefix 2>/dev/null || true)}"
NETCDF_FORTRAN_DIR="${NETCDF_FORTRAN_DIR:-$(nf-config --prefix 2>/dev/null || true)}"
HDF5_DIR="${HDF5_DIR:-${CONDA_PREFIX:-}}"      # in the conda environment, HDF5 is found automatically
for name in NETCDF_C_DIR NETCDF_FORTRAN_DIR HDF5_DIR; do
    if [ -z "${!name}" ]; then
        echo "Set $name to the folder that contains lib/ and include/." >&2
        exit 1
    fi
done

git clone --quiet --no-checkout "$FUSE_REPO" "$INSTALL_DIR"
git -C "$INSTALL_DIR" -c advice.detachedHead=false checkout --quiet "$FUSE_TAG"

# Variables given to make override those in build/Makefile, so the Makefile
# itself stays as in the FUSE repository.
cd "$INSTALL_DIR/build"
make FC=gfortran \
     F_MASTER="$INSTALL_DIR/" \
     NCDF_LIB_PATH="$NETCDF_C_DIR" \
     NCDFF_LIB_PATH="$NETCDF_FORTRAN_DIR" \
     HDF_LIB_PATH="$HDF5_DIR"

echo "Built $INSTALL_DIR/bin/fuse.exe"
