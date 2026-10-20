#!/bin/bash
# Build the FUSE version used in the paper.
#
# FUSE source: branch FUSE_KGECOMP of https://github.com/CyrilThebault/fuse,
# pinned to commit e6e23a4, plus metrics_score_guards.patch (see README.md).
#
# Usage:
#   ./build_fuse.sh [install_dir]          (default: ./fuse_kgecomp)
#
# Requirements: git, gfortran, NetCDF-C, NetCDF-Fortran and HDF5.
# The library locations are taken from nc-config / nf-config, or from the
# environment variables NETCDF_C_DIR, NETCDF_FORTRAN_DIR and HDF5_DIR
# (each the folder that contains lib/ and include/).
#
# Result: <install_dir>/bin/fuse.exe

set -euo pipefail

FUSE_REPO=https://github.com/CyrilThebault/fuse.git
FUSE_COMMIT=e6e23a4fc4ff4019bcab55f14537ea43b9525967
PATCH="$(cd "$(dirname "$0")" && pwd)/metrics_score_guards.patch"
INSTALL_DIR="$(realpath -m "${1:-fuse_kgecomp}")"

NETCDF_C_DIR="${NETCDF_C_DIR:-$(nc-config --prefix 2>/dev/null || true)}"
NETCDF_FORTRAN_DIR="${NETCDF_FORTRAN_DIR:-$(nf-config --prefix 2>/dev/null || true)}"
HDF5_DIR="${HDF5_DIR:-}"
for name in NETCDF_C_DIR NETCDF_FORTRAN_DIR HDF5_DIR; do
    if [ -z "${!name}" ]; then
        echo "Set $name to the folder that contains lib/ and include/." >&2
        exit 1
    fi
done

git clone --quiet "$FUSE_REPO" "$INSTALL_DIR"
cd "$INSTALL_DIR"
git checkout --quiet "$FUSE_COMMIT"
git apply "$PATCH"

# Variables given to make override those in build/Makefile, so the Makefile
# itself stays as in the FUSE repository.
cd build
make FC=gfortran \
     F_MASTER="$INSTALL_DIR/" \
     NCDF_LIB_PATH="$NETCDF_C_DIR" \
     NCDFF_LIB_PATH="$NETCDF_FORTRAN_DIR" \
     HDF_LIB_PATH="$HDF5_DIR"

echo "Built $INSTALL_DIR/bin/fuse.exe"
