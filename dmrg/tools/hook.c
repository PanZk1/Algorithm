#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
// 记录每个函数第一次被调用的顺序和调用深度
#define CAP 262144
static void *seen[CAP]; static int depth = 0; static FILE *out = 0;
__attribute__((no_instrument_function)) static int mark(void *fn) {
  size_t h = ((size_t)fn >> 2) % CAP;
  while (seen[h]) { if (seen[h] == fn) return 0; h = (h + 1) % CAP; }
  seen[h] = fn; return 1;
}
__attribute__((no_instrument_function)) void __cyg_profile_func_enter(void *fn, void *site) {
  depth++;
  if (mark(fn)) {
    if (!out) out = fopen("order.txt", "w");
    Dl_info i; if (dladdr(fn, &i) && i.dli_sname) fprintf(out, "%d %s\n", depth, i.dli_sname);
  }
}
__attribute__((no_instrument_function)) void __cyg_profile_func_exit(void *fn, void *site) { depth--; }
