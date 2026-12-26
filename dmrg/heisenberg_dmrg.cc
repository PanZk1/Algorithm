// 最小可运行例子：8 格点自旋 1/2 海森堡链，用 UltraDMRG 的有限 DMRG 求基态能量。
// H = Σ_i [ Sz_i Sz_{i+1} + 1/2 (S+_i S-_{i+1} + S-_i S+_{i+1}) ]
#include <iostream>
#include <vector>
#include "qlten/qlten.h"
#include "qlmps/algorithm/dmrg/dmrg.h"
#include "qlmps/one_dim_tn/mpo/mpogen/mpogen.h"
#include "qlmps/model_relevant/sites/model_site_base.h"
#include "qlmps/model_relevant/operators/operators_all.h"

using namespace qlmps;
using namespace qlten;
using special_qn::U1QN;

int main() {
  const size_t N = 8;
  sites::SpinOneHalfSite<U1QN> site;                               // 单个格点：|↑>,|↓>，量子数 2Sz
  auto site_vec = site.GenUniformSites<QLTEN_Double>(N);           // N 个相同格点
  SpinOneHalfOperators<QLTEN_Double, U1QN> op;                     // sz, sp, sm, id 算符
  auto mpo_gen = MPOGenerator<QLTEN_Double, U1QN>(site_vec);
  for (size_t i = 0; i < N - 1; ++i) {
    mpo_gen.AddTerm(1.0, {op.sz, op.sz}, {i, i + 1});
    mpo_gen.AddTerm(0.5, {op.sp, op.sm}, {i, i + 1});
    mpo_gen.AddTerm(0.5, {op.sm, op.sp}, {i, i + 1});
  }
  auto mpo = mpo_gen.GenMatReprMPO();                              // 矩阵表示的 MPO
  FiniteVMPSSweepParams params(4, 16, 16, 1.0E-10, LanczosParams(1.0E-9), "mps_heis", "tmp_heis");
  FiniteMPS<QLTEN_Double, U1QN> mps(site_vec);
  std::vector<size_t> stat_labs;
  for (size_t i = 0; i < N; ++i) stat_labs.push_back(i % 2);       // 奈尔态 ↑↓↑↓… 作为初态
  DirectStateInitMps(mps, stat_labs);
  mps.Dump(params.mps_path, true);
  double e0 = FiniteDMRG(mps, mpo, params);
  std::cout.precision(12);
  std::cout << "E0 = " << e0 << "  (exact L=8 OBC: -3.374932598688)" << std::endl;
  return 0;
}
