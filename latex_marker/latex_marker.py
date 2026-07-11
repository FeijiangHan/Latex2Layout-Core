"""Main LaTeX marker orchestrator for Latex2Layout.

Inlines \\input files, injects layout-tracking commands, and writes
paper.tex / paper_marked.tex.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import Optional, Set

from .latex_algorithm_marker import LatexAlgorithmMarker
from .latex_figure_marker import LatexFigureMarker
from .latex_heading_marker import LatexHeadingMarker
from .latex_math_marker import LatexMathMarker
from .latex_meta_marker import LatexMetaMarker
from .latex_preamble_marker import LatexPreambleMarker
from .latex_table_marker import LatexTableMarker


class LatexMarker:
    """Integrated marker for LaTeX files."""

    def __init__(self):
        self.preamble_marker = LatexPreambleMarker()
        self.meta_marker = LatexMetaMarker()
        self.figure_marker = LatexFigureMarker()
        self.table_marker = LatexTableMarker()
        self.algorithm_marker = LatexAlgorithmMarker()
        self.math_marker = LatexMathMarker()
        self.heading_marker = LatexHeadingMarker()
        self.processed_files: Set[Path] = set()
        self.file_cache: dict[str, Path] = {}

    def find_input_file(self, input_path: str, current_file: Path) -> Optional[Path]:
        cache_key = f"{current_file}:{input_path}"
        if cache_key in self.file_cache:
            return self.file_cache[cache_key]

        if not input_path.endswith('.tex'):
            input_path += '.tex'

        current_dir = current_file.parent
        search_paths = [
            current_dir / input_path,
            current_dir / 'figures' / input_path,
            current_dir / 'tables' / input_path,
            current_dir.parent / input_path,
        ]

        for path in search_paths:
            if path.exists():
                self.file_cache[cache_key] = path
                return path

        return None

    def remove_comments(self, content: str) -> str:
        lines = content.splitlines()
        processed_lines = []
        in_special_env = False
        special_envs = ['verbatim', 'algorithmic']

        for line in lines:
            for env in special_envs:
                if f'\\begin{{{env}}}' in line:
                    in_special_env = True
                    break
                if f'\\end{{{env}}}' in line:
                    in_special_env = False
                    break

            if in_special_env:
                processed_lines.append(line)
                continue

            if not line.strip():
                processed_lines.append(line)
                continue

            stripped_line = line.lstrip()

            if stripped_line.startswith('%'):
                indent = len(line) - len(stripped_line)
                processed_lines.append(' ' * indent + '%')
                continue

            result = ''
            i = 0
            while i < len(line):
                if line[i:i + 2] == '\\%':
                    result += '\\%'
                    i += 2
                    continue

                if line[i] == '%':
                    if (
                        (i == 0 or line[i - 1].isspace())
                        and (i == len(line) - 1 or line[i + 1].isspace())
                        and line.strip() == '%'
                    ):
                        result += '%'
                    elif not result.strip():
                        result = ''
                    break

                result += line[i]
                i += 1

            processed_lines.append(result.rstrip() if result.strip() else '')

        return '\n'.join(processed_lines)

    def inline_input_files(self, content: str, current_file: Path) -> str:
        if current_file in self.processed_files:
            print(f"Warning: Circular input detected for file: {current_file}")
            return content

        self.processed_files.add(current_file)

        def process_input(match):
            input_path = match.group(1)
            input_file = self.find_input_file(input_path, current_file)

            if input_file is None:
                print(f"Warning: Input file not found: {input_path} (referenced from {current_file})")
                return match.group(0)

            try:
                print(f"Processing input file: {input_file}")
                with open(input_file, 'r', encoding='utf-8') as f:
                    input_content = f.read()

                processed_content = self.inline_input_files(input_content, input_file)
                return self.remove_comments(processed_content)
            except Exception as e:
                print(f"Error processing input file {input_file}: {e}")
                return match.group(0)

        pattern = r'\\input\{([^}]+)\}'
        processed_content = re.sub(pattern, process_input, content)

        remaining_inputs = re.findall(pattern, processed_content)
        if remaining_inputs:
            print(f"Warning: Found unprocessed input commands in {current_file}: {remaining_inputs}")

        return processed_content

    def _preprocess_captionof(self, content: str) -> str:
        content = re.sub(r'\\captionof\{table\}\{([^}]*)\}', r'\\caption{\1}', content)
        content = re.sub(r'\\captionof\{figure\}\{([^}]*)\}', r'\\caption{\1}', content)
        return content

    def _preprocess_caption_star(self, content: str) -> str:
        return re.sub(r'\\caption\*\{([^}]*)\}', r'\\mycaption{\1}', content)

    def _remove_page_counter(self, content: str) -> str:
        return re.sub(r'\\setcounter\{page\}\{1\}', '', content)

    def apply_markers(self, content: str) -> str:
        processed = self._remove_page_counter(content)
        processed = self._preprocess_captionof(processed)
        processed = self._preprocess_caption_star(processed)
        processed = self.preamble_marker.insert_markers(processed)
        processed = self.meta_marker.insert_markers(processed)
        processed = self.figure_marker.insert_markers(processed)
        processed = self.table_marker.insert_markers(processed)
        processed = self.algorithm_marker.insert_markers(processed)
        processed = self.math_marker.insert_markers(processed)
        processed = self.heading_marker.insert_markers(processed)
        return processed


def process_file(input_file: str) -> bool:
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()

        marker = LatexMarker()
        base_dir = Path(input_file).parent
        base_dir.mkdir(exist_ok=True)

        print("Step 1: Processing input commands...")
        full_content = marker.inline_input_files(content, Path(input_file))

        print("Step 2: Cleaning comments...")
        full_content = marker.remove_comments(full_content)

        print("Step 3: Applying markers...")
        marked_content = marker.apply_markers(full_content)

        paper_file = base_dir / 'paper.tex'
        with open(paper_file, 'w', encoding='utf-8') as f:
            f.write(full_content)
        print(f"Complete paper saved to: {paper_file}")

        marked_file = base_dir / 'paper_marked.tex'
        with open(marked_file, 'w', encoding='utf-8') as f:
            f.write(marked_content)
        print(f"Marked paper saved to: {marked_file}")

        return True
    except Exception as e:
        print(f"Error processing file: {e}")
        return False


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description='Process LaTeX files: inline all inputs and apply layout markers'
    )
    parser.add_argument('input_file', help='Input LaTeX main file')
    args = parser.parse_args()

    return 0 if process_file(args.input_file) else 1


if __name__ == "__main__":
    raise SystemExit(main())
