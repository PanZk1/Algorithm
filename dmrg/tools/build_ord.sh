#!/bin/sh
# 编译运行最小 DMRG 例子。依赖：UltraDMRG 头文件、qlten/hptt（~/.local）、OpenBLAS、libomp、Open MPI（头文件被间接包含）
# COV=1 ./build.sh 会加覆盖率插桩，用来找出实际执行到的语句。
set -e
UD=${UD:-$HOME/projects/UltraDMRG}
CXX=/opt/homebrew/opt/llvm/bin/clang++
MPI=$(ls -d /opt/homebrew/Cellar/open-mpi/*/ | tail -1)
EXTRA=""; [ "$COV" = 1 ] && EXTRA="-finstrument-functions -O0 -DNDEBUG -rdynamic" || EXTRA="-O2"
$CXX -std=gnu++17 -isysroot $(xcrun --show-sdk-path) $EXTRA -g -fopenmp=libomp \
  -DHP_NUMERIC_BACKEND_OPENBLAS -DMPICH_SKIP_MPICXX -DOMPI_SKIP_MPICXX -DUSE_OPENBLAS -D_MPICC_H \
  -I/opt/homebrew/opt/openblas/include -I$UD/include -I$HOME/.local/include -isystem ${MPI}include \
  heisenberg_dmrg.cc hook.o -o heisenberg_dmrg_ord \
  $HOME/.local/lib/libhptt.a /opt/homebrew/opt/libomp/lib/libomp.dylib ${MPI}lib/libmpi.dylib /opt/homebrew/opt/openblas/lib/libopenblas.dylib
