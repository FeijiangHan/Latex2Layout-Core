"""Inject preamble packages and layout-tracking LaTeX commands.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from typing import List, Tuple, Optional
from pathlib import Path

class LatexPreambleMarker:
    """Insert required packages and commands into LaTeX preamble"""
    
    def __init__(self):
        self.required_packages = [
            "zref-savepos",
            "zref-user",
            "layouts"
        ]
        
        # Line number commands to be inserted after all \usepackage
        self.lineno_commands = r"""
\usepackage{framed}
\usepackage{graphicx} % for \resizebox
\usepackage{changepage} % Adjust the width of the equation
\usepackage{adjustbox} 
\usepackage{empheq} 
\usepackage{caption}
\usepackage{needspace}
\usepackage[switch]{lineno}
\linenumbers
\renewcommand{\thelinenumber}{} 
"""
        
        self.required_commands = r"""
\makeatletter
\let\old@MakeLineNo\MakeLineNo
\def\MakeLineNo{%
    \old@MakeLineNo
    \zsavepos{text-\the\c@linenumber}%
    \edef\current@linewidth{\the\linewidth}%
    \protected@write\@auxout{}{%
    \string\newlabel{line-\the\c@linenumber}{{page=\thepage,type=\@currenvir,line=\on@line, linewidth=\current@linewidth, textwidth=\the\textwidth, columnwidth=\the\columnwidth}}%
    }%
    \old@MakeLineNo
}

\newcommand{\mycaption}[1]{%
  \captionsetup{labelformat=empty}%
  \caption{#1}%
  \captionsetup{labelformat=default}%
}
\makeatother

\makeatletter
\newif\ifinfigure
\newif\ifintable

% 进入figure/table时设置标志
\let\orig@figure\figure
\let\orig@endfigure\endfigure
\renewenvironment{figure}[1][]{%
  \infiguretrue
  \orig@figure[#1]%
}{%
  \orig@endfigure
  \infigurefalse
}

\let\orig@table\table
\let\orig@endtable\endtable
\renewenvironment{table}[1][]{%
  \intabletrue
  \orig@table[#1]%
}{%
  \orig@endtable
  \intablefalse
}
\makeatother

\usepackage{etoolbox}
\newif\ifinfigure
\newif\ifintable
\newif\ifinfigurestar
\newif\ifintablestar

\AtBeginEnvironment{figure}{\infiguretrue}
\AtEndEnvironment{figure}{\infigurefalse}
\AtBeginEnvironment{table}{\intabletrue}
\AtEndEnvironment{table}{\intablefalse}

\AtBeginEnvironment{figure*}{\infiguretrue}
\AtEndEnvironment{figure*}{\infigurefalse}
\AtBeginEnvironment{table*}{\intabletrue}
\AtEndEnvironment{table*}{\intablefalse}


\makeatletter
% 1) Counter for \fbox
\newcounter{fboxcnt}

% 2) Backup original \fbox
\let\orig@fbox\fbox

% 3) Redefine \fbox
\renewcommand{\fbox}[1]{%
% a) New number and save baseline position
\refstepcounter{fboxcnt}%
%
% b) Measure in the dark: put content into \@tempboxa
\setbox\@tempboxa=\hbox{#1}%
\ifdim\wd\@tempboxa<\dimexpr\linewidth+0.5\marginparsep+0.5\marginparwidth\relax
    % \setbox\@tempboxa=\hbox{#1}%
\else
    \setbox\@tempboxa=\hbox{\vbox{#1}}%
\fi
% c) Write to aux: width, height, depth
\protected@write\@auxout{}{%
\string\newlabel{width}{{\the\wd\@tempboxa}}}%
\protected@write\@auxout{}{%
\string\newlabel{height}{{\the\ht\@tempboxa}}}%
\protected@write\@auxout{}{%
\string\newlabel{depth}{{\the\dp\@tempboxa}}}%
%
% d) Output based on measurement results
\setbox\@tempboxa=\hbox{#1}%
\setlength{\fboxrule}{0pt}% You can adjust the frame line thickness here
\setlength{\fboxsep}{0pt}
\ifdim\wd\@tempboxa<\dimexpr\linewidth+0.5\marginparsep+0.5\marginparwidth\relax
\orig@fbox{\zsavepos{base}#1}
\else
\orig@fbox{\zsavepos{base}\vbox{#1}}
\fi
}

% 4) Auto-wrapping function for float content
\newcommand{\autowrapfloat}[1]{%
    \fbox{#1}% 直接使用增强的fbox包装内容
}

\let\original@includegraphics\includegraphics
\renewcommand{\includegraphics}[2][]{%
  \ifinfigure
    % First put the image into a box to measure the width
    \setbox0=\hbox{\original@includegraphics[#1]{#2}}%
    % Get the box width
    \dimen0=\wd0
    % Determine if scaling is needed based on width
    \ifdim\dimen0>\linewidth
        \centering\fbox{\zlabel{figure}\resizebox{\linewidth}{!}{\original@includegraphics[#1]{#2}}}%
    \else
        \fbox{\zlabel{figure}\original@includegraphics[#1]{#2}}%
    \fi
  \else
    \ifintable
        \fbox{\zlabel{figure}\original@includegraphics[#1]{#2}}%
    \else
        \original@includegraphics[#1]{#2}%
    \fi
  \fi
}

\newcounter{fbox@tabular@level}
\let\orig@tabular\tabular
\let\endorig@tabular\endtabular
\renewenvironment{tabular}[2][]{%
    \stepcounter{fbox@tabular@level}%
    \begin{lrbox}{\@tempboxa}%
    \orig@tabular[#1]{#2}%
}{%
    \endorig@tabular
    \end{lrbox}%
    \ifnum\value{fbox@tabular@level}=1
        \ifintable
            % Measure the width and height of the table
            \newdimen\my@tabwidth
            \newdimen\my@tabheight
            \my@tabwidth=\wd\@tempboxa
            \my@tabheight=\ht\@tempboxa
            \advance\my@tabheight by \dp\@tempboxa
            % Judge if the height exceeds
            \ifdim\my@tabheight>\textheight
                % The height exceeds, scale down to 0.5
                \fbox{\zlabel{table}\scalebox{0.7}{\usebox{\@tempboxa}}}%
            \else
                % Only judge the width
                \ifdim\my@tabwidth>\linewidth
                    \fbox{\zlabel{table}\resizebox{\linewidth}{!}{\usebox{\@tempboxa}}}%
                \else
                    \fbox{\zlabel{table}\usebox{\@tempboxa}}%
                \fi
            \fi
        \else
            \ifinfigure
                \newdimen\my@tabwidth
                \newdimen\my@tabheight
                \my@tabwidth=\wd\@tempboxa
                \my@tabheight=\ht\@tempboxa
                \advance\my@tabheight by \dp\@tempboxa
                \ifdim\my@tabheight>\textheight
                    \fbox{\zlabel{table}\scalebox{0.5}{\usebox{\@tempboxa}}}%
                \else
                    \ifdim\my@tabwidth>\linewidth
                        \fbox{\zlabel{table}\resizebox{\linewidth}{!}{\usebox{\@tempboxa}}}%
                    \else
                        \fbox{\zlabel{table}\usebox{\@tempboxa}}%
                    \fi
                \fi
            \else
                \usebox{\@tempboxa}%
            \fi
        \fi
    \else
        \usebox{\@tempboxa}%
    \fi
    \addtocounter{fbox@tabular@level}{-1}%
}

\makeatother

\DeclareCaptionFormat{boxed}{\fbox{#1#2#3}}
\captionsetup[figure]{format=boxed}
\captionsetup[table]{format=boxed}
"""

    def _preprocess_content(self, content: str) -> str:
        """预处理 LaTeX 内容"""
        # 首先删除 \section 后面的 \columnbreak
        content = re.sub(
            r'(\\section\*?\{[^}]*\})\s*\\columnbreak',
            r'\1',
            content
        )
        
        # 直接返回内容，不进行空行处理
        return content

    def _find_document_begin(self, content: str) -> int:
        """Find the position of \begin{document}"""
        match = re.search(r'\\begin\{document\}', content)
        return match.start() if match else -1

    def _find_package_insertions(self, content: str) -> List[Tuple[int, str]]:
        """Find position to insert packages and lineno commands"""
        # Look for last \usepackage command
        last_package = list(re.finditer(r'\\usepackage(\[.*?\])?\{.*?\}', content))
        if last_package:
            pos = last_package[-1].end()
        else:
            # If no packages found, insert after documentclass
            doc_class = re.search(r'\\documentclass(\[.*?\])?\{.*?\}', content)
            if doc_class:
                pos = doc_class.end()
            else:
                return []
        
        # Prepare the text to insert: required packages followed by lineno commands
        packages_text = '\n'.join(f"\\usepackage{{{pkg}}}" for pkg in self.required_packages)
        insert_text = f"\n\n{packages_text}\n{self.lineno_commands}"
        return [(pos, insert_text)]

    def _expand_input_commands(self, content: str, base_dir: str) -> str:
        """展开所有 \input 命令为实际内容"""
        def replace_input(match):
            input_path = match.group(1)
            input_path = input_path.replace('.tex', '')
            input_file = Path(base_dir) / f"{input_path}.tex"
            if not input_file.exists():
                print(f"Warning: Input file not found: {input_file}")
                return match.group(0)
            
            try:
                with open(input_file, 'r', encoding='utf-8') as f:
                    input_content = f.read()
                return self._expand_input_commands(input_content, str(input_file.parent))
            except Exception as e:
                print(f"Error processing input file {input_file}: {str(e)}")
                return match.group(0)
        
        pattern = r'\\input\{([^}]+)\}'
        return re.sub(pattern, replace_input, content)

    def insert_markers(self, content: str, base_dir: str = '.') -> str:
        """插入所需的包和命令到 LaTeX 导言区"""
        # 展开所有 \input 命令
        content = self._expand_input_commands(content, base_dir)
        
        # 预处理内容
        content = self._preprocess_content(content)
        
        # 检查并移除已有的行号命令
        if re.search(r'\\usepackage\[\w*\]{lineno}', content):
            content = re.sub(r'\\usepackage\[\w*\]{lineno}\s*\\linenumbers\s*\\renewcommand\{\\thelinenumber\}\{\}\s*', '', content)

        # Find \begin{document}
        doc_begin = self._find_document_begin(content)
        if doc_begin == -1:
            print("Warning: \\begin{document} not found")
            return content
        
        # Find position for package and lineno command insertions
        package_insertions = self._find_package_insertions(content)
        
        # Prepare all insertions
        all_insertions = package_insertions + [(doc_begin, f"\n\n{self.required_commands}\n")]
        
        # Insert after \begin{document}
        all_insertions.append((doc_begin + len(r'\begin{document}'), r"""
\makeatletter
\protected@write\@auxout{}{
    \string\newlabel{columnwidth}{{\the\columnwidth}}
}
\protected@write\@auxout{}{
    \string\newlabel{textwidth}{{\the\textwidth}}
}
\protected@write\@auxout{}{
    \string\newlabel{lineheight}{{\the\baselineskip}}
}
\protected@write\@auxout{}{
    \string\newlabel{linewidth}{{\the\linewidth}}
}
\protected@write\@auxout{}{
    \string\newlabel{textheight}{{\the\textheight}}
}
\protected@write\@auxout{}{
    \string\newlabel{paperheight}{{\the\paperheight}}
}
\protected@write\@auxout{}{
    \string\newlabel{headsep}{{\the\headsep}}
}
\protected@write\@auxout{}{
    \string\newlabel{footskip}{{\the\footskip}}
}
\makeatother
"""))
        
        # Sort insertions by position in reverse order
        all_insertions.sort(key=lambda x: x[0], reverse=True)
        
        # Apply insertions
        marked_content = content
        for pos, text in all_insertions:
            marked_content = marked_content[:pos] + text + marked_content[pos:]
        
        return marked_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """处理 LaTeX 文件并插入所需的包和命令"""
    try:
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            with open(input_file, 'r', encoding='latin-1') as f:
                content = f.read()
        
        base_dir = str(Path(input_file).parent)
        marker = LatexPreambleMarker()
        marked_content = marker.insert_markers(content, base_dir)
        
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(marked_content)
            print(f"Marked content saved to: {output_file}")
        
        return marked_content
    except Exception as e:
        print(f"Error processing file: {str(e)}")
        return None

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Insert required packages and commands into LaTeX preamble')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    args = parser.parse_args()
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    main()
