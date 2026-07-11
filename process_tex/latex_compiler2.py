"""Compile marked LaTeX sources and collect PDF/AUX outputs.

Author: Feijiang Han
Copyright (c) 2026
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional
from tqdm import tqdm

__all__ = ['LatexCompiler']

class LatexCompiler:
    def __init__(self, output_dir: str = "output"):
        self.base_output_dir = Path(output_dir)
        self.required_packages = [
            'texlive-latex-base',
            'texlive-latex-extra',
            'texlive-fonts-recommended',
            'texlive-fonts-extra',
            'texlive-publishers',
            'texlive-science'
        ]

    def _check_latex_packages(self) -> bool:
        try:
            subprocess.run(['kpsewhich', '--version'], capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError:
            print("Error: TeX Live not installed")
            return False

    def _prepare_output_dir(self, tex_file: Path, output_path: Optional[Path] = None) -> Path:
        if output_path:
            output_dir = output_path
            output_dir.mkdir(parents=True, exist_ok=True)
        else:
            self.base_output_dir.mkdir(parents=True, exist_ok=True)
            output_dir = self.base_output_dir / tex_file.parent.name
            output_dir.mkdir(parents=True, exist_ok=True)
        
        output_dir.chmod(0o777)
        
        # 清理输出目录中的现有文件
        for item in output_dir.glob('*'):
            if item.is_file():
                item.unlink()
            elif item.is_dir():
                shutil.rmtree(item)
        
        return output_dir

    def compile(self, input_file: str, output_file: Optional[str] = None, clean_auxiliary: bool = False) -> bool:
        def read_file_with_encodings(file_path: str) -> str:
            encodings = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            
            try:
                with open(file_path, 'rb') as f:
                    return f.read().decode('utf-8', errors='ignore')
            except Exception as e:
                raise RuntimeError(f"Failed to read {file_path}: {str(e)}")

        try:
            input_path = Path(input_file).resolve()
            if not input_path.exists():
                print(f"Error: Input file not found: {input_file}")
                return False

            input_dir = input_path.parent
            tex_name = input_path.stem

            output_path = None
            if output_file:
                output_path = Path(output_file).resolve()
                if output_path.suffix == '.pdf':
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path = output_path.parent
                else:
                    output_path.mkdir(parents=True, exist_ok=True)

            self.input_dir = input_dir
            if not self._check_latex_packages():
                return False

            output_dir = self._prepare_output_dir(input_path, output_path).resolve()
            temp_dir = Path('/tmp/latex_compile')
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            temp_dir.mkdir(parents=True)
            temp_dir.chmod(0o777)
            
            try:
                def copy_with_dirs(src_dir: Path, dst_dir: Path):
                    for item in src_dir.glob('**/*'):
                        if item.is_file():
                            relative_path = item.relative_to(src_dir)
                            dst_path = dst_dir / relative_path
                            dst_path.parent.mkdir(parents=True, exist_ok=True)
                            
                            if item.suffix.lower() in ['.tex', '.bib', '.bst', '.aux']:
                                try:
                                    content = read_file_with_encodings(str(item))
                                    with open(dst_path, 'w', encoding='utf-8') as f:
                                        f.write(content)
                                except Exception as e:
                                    print(f"Warning: Failed to copy file {item}: {str(e)}")
                                    shutil.copy2(item, dst_path)
                            else:
                                shutil.copy2(item, dst_path)

                with tqdm(total=6, desc="Compiling LaTeX", bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}') as pbar:
                    pbar.set_description("Copying files")
                    copy_with_dirs(input_dir, temp_dir)
                    pbar.update(1)
                    
                    compile_success = True
                    for i in range(4):
                        cmd = ['pdflatex', '-interaction=nonstopmode', '-shell-escape', 
                              '-file-line-error', f"{tex_name}.tex"]
                        if i == 1:
                            pbar.set_description("Running BibTeX")
                            cmd = ['bibtex', f"{tex_name}.aux"]
                        else:
                            pbar.set_description(f"LaTeX pass {i if i < 2 else i-1}/3")
                        
                        result = subprocess.run(cmd, capture_output=True, text=True, cwd=temp_dir)
                        if result.returncode != 0 and i != 1:
                            error_lines = [
                                line for line in result.stdout.split('\n')
                                if line.startswith('!') or '.tex:' in line
                            ]
                            if error_lines:
                                print("\nError:")
                                print('\n'.join(error_lines[:3]))
                            compile_success = False
                            break
                        pbar.update(1)
                    
                    if not compile_success:
                        return False
                    
                    pbar.set_description("Copying output files")
                    # 确定输出文件名
                    output_pdf_name = "paper.pdf"
                    if output_file and Path(output_file).suffix == '.pdf':
                        output_pdf_name = Path(output_file).name
                    
                    # 确保输出目录存在
                    output_dir.mkdir(parents=True, exist_ok=True)
                    
                    # 检查必要文件是否生成
                    required_files = ['.pdf', '.aux', '.log']
                    for ext in required_files:
                        src = temp_dir / f"{tex_name}{ext}"
                        if not src.exists() or src.stat().st_size == 0:
                            print(f"Error: Required file not generated or empty: {tex_name}{ext}")
                            return False
                    
                    # 复制所有生成的文件
                    for ext in ['.pdf', '.aux', '.log', '.bbl', '.blg']:
                        src = temp_dir / f"{tex_name}{ext}"
                        if src.exists():
                            dst_name = output_pdf_name if ext == '.pdf' else f"paper{ext}"
                            dst_path = output_dir / dst_name
                            dst_path.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(src, dst_path)
                    
                    dst_tex_path = output_dir / f"paper.tex"
                    dst_tex_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(temp_dir / f"{tex_name}.tex", dst_tex_path)
                    pbar.update(1)
                    
                    print(f"\nOutput PDF: {output_dir}/{output_pdf_name}")
                    return True

            finally:
                if temp_dir.exists():
                    shutil.rmtree(temp_dir)

        except Exception as e:
            print(f"Error: {str(e)}")
            return False

def compile_latex(input_file: str, output_file: Optional[str] = None, clean_auxiliary: bool = False) -> bool:
    return LatexCompiler().compile(input_file, output_file, clean_auxiliary)

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Compile LaTeX files')
    parser.add_argument('input_file', help='Input LaTeX file', nargs='?')
    parser.add_argument('--output', '-o', help='Output file or directory path')
    parser.add_argument('--clean', action='store_true', help='Clean auxiliary files')
    parser.add_argument('--install-deps', action='store_true', help='Install dependencies')
    
    args = parser.parse_args()
    
    if args.install_deps:
        compiler = LatexCompiler()
        try:
            subprocess.run(['sudo', 'apt-get', 'install', '-y'] + compiler.required_packages, check=True)
            if not args.input_file:
                return 0
        except subprocess.CalledProcessError:
            return 1
    
    if not args.input_file:
        parser.error("input_file is required unless using --install-deps")
    
    return 0 if compile_latex(args.input_file, args.output, args.clean) else 1

if __name__ == "__main__":
    main()
