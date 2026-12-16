# 刷题训练场（LeetCode 150 · C++）

以《LeetCode 题解（C++版）》的 150 道题为题库，按**解题方法**重新编排的离线刷题 App。可以装到手机主屏幕。

## 内容

| 板块 | 内容 |
|---|---|
| 新手入门 | 拆题五步法、推荐学习顺序、16 个方法模块的讲解（是什么 / 什么时候用 / 拆题步骤 / C++ 模板 / 复杂度 / 易错点） |
| 方法模块 | 150 题按方法归类：哈希表、双指针、滑动窗口、二分、链表、栈与单调栈、二叉树遍历、分治与构造、回溯、BFS 与图、动态规划、贪心、排序与区间、位运算与数学、矩阵与模拟、字符串解析 |
| 题目页 | 中文题干、示例、约束、限时思考、思路草稿；可逐项展开：看到的条件、提示、拆题思路、最佳解、次优解、易错点、C++ 代码；自评；长期笔记与思路记录 |
| 条件联想 | 50 条“看到什么条件 → 想到哪个模块 → 为什么”，可搜索 |
| C++ 知识 | 141 张速答卡：容器选择、vector、string、哈希表、栈队列堆、algorithm、语法与类型、指针与内存、复杂度直觉、现代 C++ |
| 滚动考察 | 题目（60–120 秒思考）、C++ 卡（1–3 秒反应）、条件联想（3 秒选模块）穿插出题，间隔重复安排复习 |
| 我的笔记 | 汇总所有笔记和思路记录，支持搜索、备份和恢复 |

## 文件

```
modules.txt        16 个方法模块的讲解
problems/*.txt     150 道题（每个模块一个文件）
signals.txt        条件 → 模块 联想表
cpp_cards.txt      C++ 速答卡
template.html      App 页面
build.py           构建脚本：编译并运行每道题的 C++ 测试，然后生成 app/
app/               生成结果（index.html、manifest、sw.js、图标），可以直接部署
```

## 构建

```bash
python3 build.py            # 用 clang++ 编译、运行 150 道题的测试，然后生成 app/
python3 build.py --no-test  # 只生成页面
```

每道题的 `## code` 会和 `## test` 拼成一个程序，编译运行，测试用 `assert` 检查结果。任何一题编译失败或测试不通过，构建都会停下来。

## 题目块格式

```
@@ two-sum                    ← LeetCode 的 slug（用于原题链接）
title: Two Sum
cn: 两数之和
lc: 1
level: Easy
module: hash                  ← 主模块
also: twoptr                  ← 也用到的模块（可选）
signals: 无序数组 | 找一对元素和为 target
## statement / ## examples / ## constraints
## think / ## hint / ## best / ## alt / ## pitfalls
## code
## test                       ← 在 main() 里执行，已声明 Solution s;
```

## 使用

- 电脑：直接用浏览器打开 `app/index.html`。
- 手机：把 `app/` 部署到 https 地址（如 GitHub Pages），用 Safari 打开，点“分享 → 添加到主屏幕”。
- 进度、笔记、思路记录都保存在当前浏览器里，换设备用“我的笔记 → 备份与恢复”。
