/**
 * 基于 TypeScript 编译器 API 计算注释注入的安全边界（M35 代码梳理辅助工具）。
 *
 * 输出 JSON 映射：相对仓库路径 -> { unsafe: number[], jsx: number[] }
 * - unsafe：禁止在其上方插入前置注释的行（JSX 文本、JSX 标签属性区间、
 *   跨行字符串/模板字面量内部、跨行块注释内部）。
 * - jsx：位于 JSX 元素/片段内部，前置注释必须使用 JSX 花括号注释形式，
 *   否则双斜杠注释会被当作可见文本渲染到页面上。
 *
 * 用法（在 frontend 目录执行）：
 *   node scripts/compute-unsafe-lines.mjs --out ../.annotate-boundaries.json
 */
// 模块依赖：节点，供本文件使用
import fs from 'node:fs';
// 模块依赖：节点，供本文件使用
import path from 'node:path';
// 模块依赖：节点，供本文件使用
import { fileURLToPath } from 'node:url';
// 模块依赖：import ts from 'typescript';，供本文件使用
import ts from 'typescript';

// 声明 FRONTEND：保存当前计算或界面状态
const FRONTEND = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
// 前端根目录，兼容 Windows 路径。
const ROOT = path.resolve(FRONTEND, '..');
// 仓库根目录。
const args = process.argv.slice(2);
// 命令行参数。
const outIdx = args.indexOf('--out');
// 输出文件路径参数下标。
const OUT = outIdx >= 0 ? path.resolve(args[outIdx + 1]) : path.join(ROOT, '.annotate-boundaries.json');
// 结果输出路径。

/** 遍历前端自研源码文件（排除依赖、构建产物与走查脚本）。 */
function sourceFiles() {
  // 声明 hits：保存当前计算或界面状态
  const hits = [];
  // 收集待分析文件。
  const walk = (dir) => {
    // 递归遍历目录。
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      // 列出目录项。
      const full = path.join(dir, e.name);
      // 拼接完整路径。
      if (e.isDirectory()) {
        // 子目录继续递归。
        if (!['node_modules', 'dist', '.git'].includes(e.name)) walk(full);
        // 处理continue;
        continue;
      }
      // 条件分支：名称，按判定结果选择执行路径
      if (/\.(ts|tsx|mjs|js)$/.test(e.name)) {
        // 仅分析脚本与源码类型。
        hits.push(full);
      }
    }
  };
  // 处理walk(path.join(FRONTEND, 'src'));
  walk(path.join(FRONTEND, 'src'));
  // 前端应用源码。
  walk(path.join(FRONTEND, 'scripts'));
  // 前端走查脚本。
  return hits;
}

/** 计算单个文件的安全边界。 */
function analyze(file) {
  // 声明 text：保存当前计算或界面状态
  const text = fs.readFileSync(file, 'utf8');
  // 读取源码文本。
  const lines = text.split('\n');
  // 按行拆分。
  const lineOf = (pos) => text.slice(0, pos).split('\n').length;
  // 将字符偏移转换为 1-based 行号。
  const rel = path.relative(ROOT, file).replace(/\\/g, '/');
  // 相对仓库路径作为输出键。
  const unsafe = new Set();
  // 不可插入前置注释的行集合。
  const attr = new Set();
  // JSX 属性行：不可前置插入，但允许行尾块注释。
  const jsx = new Set();
  // 需要 JSX 注释语法的行集合。
  const isTsx = file.endsWith('.tsx');
  // 仅 TSX 存在 JSX 语法。
  const sf = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true,
    // 处理isTsx ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
    isTsx ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  // 构建语法树。

  // 声明 markInterior：节点
  const markInterior = (node) => {
    // 标记跨行字符串/模板字面量的内部行为 unsafe。
    const a = lineOf(node.getStart(sf));
    // 起始行。
    const b = lineOf(node.getEnd());
    // 结束行。
    for (let i = a + 1; i <= b; i++) unsafe.add(i);
    // 内部行（含结束行尾随内容所在行）禁止插入。
  };
  // 声明 markAll：节点
  const markAll = (node) => {
    // 标记节点覆盖的全部行为 unsafe。
    const a = lineOf(node.getStart(sf));
    // 声明 b：节点
    const b = lineOf(node.getEnd());
    // 声明 i：保存当前计算或界面状态
    for (let i = a; i <= b; i++) unsafe.add(i);
  };
  // 声明 state：保存当前计算或界面状态
  const state = new Map();
  // 行号 -> 上下文（jsx 子节点 / ts 表达式），按 AST 后写覆盖以支持嵌套。
  const setState = (a, b, v) => {
    // 将区间内行标记为指定上下文。
    for (let i = a; i <= b; i++) state.set(i, v);
  };
  // 声明 markJsxChildren：保存当前计算或界面状态
  const markJsxChildren = (opening, closing) => {
    // 仅标记 JSX 开标签下一行至闭标签之间的子节点区域。
    setState(lineOf(opening.getEnd()) + 1, lineOf(closing.getStart()), 'jsx');
  };
  // 声明 markTsContext：节点
  const markTsContext = (node) => {
    // 标记 JSX 表达式内部为普通 TS 表达式上下文。
    setState(lineOf(node.getStart(sf)) + 1, lineOf(node.getEnd()), 'ts');
  };

  // 声明 visit：节点
  const visit = (node) => {
    // 递归遍历 AST 节点。
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node) || ts.isTemplateExpression(node)) {
      // 跨行字符串或模板字面量。
      markInterior(node);
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isJsxText(node)) {
      // JSX 纯文本行禁止在其内部插入注释；混合标签行允许上方插 JSX 注释。
      const a = lineOf(node.getStart(sf));
      // 声明 b：节点
      const b = lineOf(node.getEnd());
      // 声明 i：保存当前计算或界面状态
      for (let i = a; i <= b; i++) {
        // 逐行检查文本节点覆盖的行。
        const ln = lines[i - 1] ?? '';
        // 取该行源码。
        if (!ln.includes('<') && !ln.includes('{')) unsafe.add(i);
      }
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      // JSX 多行标签属性列表的中间行禁止插入注释；标签起始行上方允许插入。
      const nameEnd = node.tagName.getEnd();
      // 标签名结束位置。
      const a = lineOf(nameEnd);
      // 属性区起始行。
      const b = lineOf(node.getEnd());
      // 属性区结束行。
      if (b > a) for (let i = a + 1; i < b; i++) {
        // 属性区中间行仅允许行尾块注释；结束行（含 > 或 />）留空避免注释落到标签外。
        unsafe.add(i);
        // 处理attr.add(i);
        attr.add(i);
      }
      // 条件分支：if (b > a) unsafe.add(b);，按判定结果选择执行路径
      if (b > a) unsafe.add(b);
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isJsxElement(node)) {
      // JSX 元素的子节点区间。
      markJsxChildren(node.openingElement, node.closingElement);
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isJsxFragment(node)) {
      // JSX 片段的子节点区间。
      markJsxChildren(node.openingFragment, node.closingFragment);
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isJsxExpression(node)) {
      // JSX 花括号表达式内部按普通 TS 语法处理。
      markTsContext(node);
    }
    // 条件分支：节点，按判定结果选择执行路径
    if (ts.isConditionalExpression(node)) {
      // 多行三元表达式的独立分支行属于 TS 上下文，花括号注释在此非法。
      const qLine = lineOf(node.questionToken.getEnd());
      // 问号所在行。
      if (lineOf(node.whenTrue.getStart(sf)) > qLine) state.set(lineOf(node.whenTrue.getStart(sf)), 'ts');
      // 条件成立分支起始行。
      const cLine = lineOf(node.colonToken.getEnd());
      // 冒号所在行。
      if (lineOf(node.whenFalse.getStart(sf)) > cLine) state.set(lineOf(node.whenFalse.getStart(sf)), 'ts');
      // 条件不成立分支起始行。
    }
    // 处理节点
    ts.forEachChild(node, visit);
    // 继续遍历子节点；嵌套的 JSX 元素会覆盖外层 ts 上下文。
  };
  // 处理visit(sf);
  visit(sf);
  // 最终 JSX 注释区间 = 上下文为 jsx 且非 unsafe 的行。
  for (const [i, v] of state) {
    // 逐行判定。
    if (v === 'jsx' && !unsafe.has(i)) jsx.add(i);
  }

  // 块注释内部行同样禁止插入。
  const blockRe = /\/\*[\s\S]*?\*\//g;
  // 匹配块注释。
  let m;
  // 匹配结果。
  while ((m = blockRe.exec(text))) {
    // 逐个块注释处理。
    const a = lineOf(m.index);
    // 声明 b：保存当前计算或界面状态
    const b = lineOf(m.index + m[0].length);
    // 声明 i：保存当前计算或界面状态
    for (let i = a + 1; i <= b; i++) unsafe.add(i);
  }
  // 返回return {，交付给调用方或渲染层
  return {
    // 输出该文件的边界集合。
    unsafe: [...unsafe].filter((i) => i >= 1 && i <= lines.length).sort((a, b) => a - b),
    // 处理排序
    attr: [...attr].filter((i) => i >= 1 && i <= lines.length).sort((a, b) => a - b),
    // 处理排序
    jsx: [...jsx].filter((i) => i >= 1 && i <= lines.length).sort((a, b) => a - b),
  };
}

// 声明 结果：结果
const result = {};
// 汇总所有文件的边界。
for (const f of sourceFiles()) {
  // 逐个文件分析。
  result[path.relative(ROOT, f).replace(/\\/g, '/')] = analyze(f);
}
// 处理结果、JSON 编解码
fs.writeFileSync(OUT, JSON.stringify(result), 'utf8');
// 写出 JSON 供 Python 注入器使用。
console.log(`analyzed ${Object.keys(result).length} files -> ${OUT}`);
