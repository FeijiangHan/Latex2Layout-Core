"""Wrap LaTeX math environments with layout-tracking empheq boxes.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import Optional

class LatexMathMarker:
    """Replaces standard LaTeX math environments with boxed empheq environments."""
    
    def __init__(self):
        # 匹配 display math
        self.display_math_pattern = re.compile(
            r'\\\[(.*?)\\\]',
            re.DOTALL
        )
        
        # 匹配 $$ ... $$ 形式的数学公式
        self.double_dollar_pattern = re.compile(
            r'\$\$(.*?)\$\$',
            re.DOTALL
        )
        
        # 匹配数学环境
        self.math_envs = ['equation', 'align', 'eqnarray', 'multline', 'gather']
        self.math_pattern = re.compile(
            r'\\begin\{(' + '|'.join(self.math_envs) + r')(\*?)\}(.*?)\\end\{\1\2\}',
            re.DOTALL
        )
        
        # 专门匹配 eqnarray 环境
        self.eqnarray_pattern = re.compile(
            r'\\begin\{eqnarray\*?\}(.*?)\\end\{eqnarray\*?\}',
            re.DOTALL
        )

    def _convert_double_dollar(self, content: str) -> str:
        """将 $$ ... $$ 转换为 equation 环境"""
        def replace_double_dollar(match):
            inner_content = match.group(1).strip()
            # 保持内容不变，转换为 equation 环境
            return f"\\begin{{equation}}\n{inner_content}\n\\end{{equation}}"
            
        return self.double_dollar_pattern.sub(replace_double_dollar, content)

    def _convert_eqnarray_to_align(self, content: str) -> str:
        """将 eqnarray 环境转换为 align 环境"""
        def replace_eqnarray(match):
            star = '*' if match.group(0).startswith(r'\begin{eqnarray*}') else ''
            inner_content = match.group(1).strip()
            return f"\\begin{{align{star}}}\n{inner_content}\n\\end{{align{star}}}"
        
        return self.eqnarray_pattern.sub(replace_eqnarray, content)

    def _convert_display_math(self, content: str) -> str:
        """将 \[ ... \] 转换为 equation 环境，保持内容不变"""
        def replace_display_math(match):
            inner_content = match.group(1).strip()
            # 保持内容不变，只改变环境，移除多余空行
            return f"\\begin{{equation}}\n{inner_content}\\end{{equation}}"
            
        return self.display_math_pattern.sub(replace_display_math, content)

    def _replace_with_empheq(self, content: str) -> str:
        """将数学环境替换为 empheq 环境，保持内容不变"""
        def replace_math_env(match):
            env_type = match.group(1)  # equation, align 等
            star = match.group(2)      # * 或空
            inner_content = match.group(3).strip()  # 环境内容，移除前后空白
            
            # 移除内容中的多余空行，但保留单个换行
            inner_content = re.sub(r'\n\s*\n+', '\n', inner_content)
            
            # 在内容前添加 \zlabel{math}，在结束前添加 \zsavepos{math-end}
            return (
                f"\\begin{{adjustwidth}}{{-1em}}{{-1em}}\n"
                f"\\begin{{empheq}}[box=\\fbox]{{{env_type}{star}}}\n"
                f"\\zlabel{{math}}\n{inner_content}\n"
                f"\\zsavepos{{math-end}}\n"
                f"\\end{{empheq}}\n"
                f"\\end{{adjustwidth}}"
            )
        return self.math_pattern.sub(replace_math_env, content)

    def _convert_talign_to_align(self, content: str) -> str:
        """将 talign 环境转换为 align 环境"""
        # 替换 begin{talign}
        content = re.sub(r'\\begin\{talign\*?\}', lambda m: m.group(0).replace('talign', 'align'), content)
        # 替换 end{talign}
        content = re.sub(r'\\end\{talign\*?\}', lambda m: m.group(0).replace('talign', 'align'), content)
        return content

    def insert_markers(self, content: str) -> str:
        """处理所有数学环境"""
        print("Processing math environments...")
        original_content = content
        
        # 步骤1：转换 talign 为 align
        content = self._convert_talign_to_align(content)
        
        # 步骤2：转换 $$ ... $$ 为 equation 环境
        content = self._convert_double_dollar(content)
        
        # 步骤3：转换 eqnarray 为 align
        content = self._convert_eqnarray_to_align(content)
        
        # 步骤4：转换 \[ ... \] 为 equation 环境
        content = self._convert_display_math(content)
        
        # 步骤5：将数学环境替换为 empheq
        final_content = self._replace_with_empheq(content)

        # 如果有修改，提示用户添加 empheq 包
        if final_content != original_content:
            print("\nNote: Add '\\usepackage{empheq}' to your LaTeX preamble.")

        return final_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """Process a LaTeX file: convert display math and replace environments with empheq."""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        marker = LatexMathMarker() # Renamed conceptually, class name kept
        processed_content = marker.insert_markers(content)
        
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(processed_content)
            print(f"Processed content saved to: {output_file}")
        
        return processed_content
        
    except Exception as e:
        print(f"Error processing file: {str(e)}")
        return None

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Convert display math and wrap math environments with boxed empheq.')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    
    args = parser.parse_args()
    
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    main()
