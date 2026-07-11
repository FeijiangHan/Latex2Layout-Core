"""Parse LaTeX AUX files into structured JSON.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
import json

@dataclass
class TextElement:
    """文本元素的数据类"""
    line_number: int  # aux文件中的行号
    x: int  # x坐标
    y: int  # y坐标
    column: int  # 栏号（1或2）
    page: int  # 页号
    element_type: str  # 'text', 'list', 'reference' + '-start', '-end', '-line'
    block_type: str  # 'text', 'list', 'reference'
    tex_line: Optional[int] = None  # 原始tex文件的行号
    line_id: Optional[int] = None  # text-N 中的N
    line_width: Optional[float] = None  # 行宽度
    text_width: Optional[float] = None  # 文本宽度
    column_width: Optional[float] = None  # 列宽度

@dataclass
class BlockElement:
    """块级元素（title, author等）的数据类"""
    line_number: int  # aux文件中的行号
    element_type: str  # 元素类型
    base_x: Optional[int] = None  # 基准x坐标
    base_y: Optional[int] = None  # 基准y坐标
    width: Optional[float] = None  # 宽度
    height: Optional[float] = None  # 高度
    depth: Optional[float] = None  # 深度
    page: Optional[int] = None  # 页号

class AuxPreprocessor:
    """预处理aux文件的类"""
    
    def __init__(self):
        # 基本元素类型
        self.block_elements = [
            'title', 'author', 'abstract', 'heading', 'footnote',
            'figure', 'table', 'figure caption', 'table caption', 'math',
            'algorithm', 'algorithm caption',
            # 新增块级元素
            'referee', 'textblock', 'date', 'logo', 'signature', 'author'
        ]
        
        # 编译正则表达式
        self.patterns = {
            'page': re.compile(r'\\zref@newlabel{([^}]*)}{(?:\\default{(\d*)})?\\page{(\d+)}[^}]*}'),
            'base': re.compile(r'\\zref@newlabel{base}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'width': re.compile(r'\\newlabel{width}{{([\d.]+)pt}}'),
            'height': re.compile(r'\\newlabel{height}{{([\d.]+)pt}}'),
            'depth': re.compile(r'\\newlabel{depth}{{([\d.]+)pt}}'),
            # 文本相关模式
            'text_start': re.compile(r'\\zref@newlabel{text-start}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'text_end': re.compile(r'\\zref@newlabel{text-end}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'text_line': re.compile(r'\\zref@newlabel{text-\d+}{\\posx{(\d+)}\\posy{(\d+)}}'),
            # 列表相关模式
            'list_start': re.compile(r'\\zref@newlabel{list-start}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'list_end': re.compile(r'\\zref@newlabel{list-end}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'list_line': re.compile(r'\\zref@newlabel{list-\d+}{\\posx{(\d+)}\\posy{(\d+)}}'),
            # 参考文献相关模式
            'ref_start': re.compile(r'\\zref@newlabel{reference-start}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'ref_end': re.compile(r'\\zref@newlabel{reference-end}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'ref_line': re.compile(r'\\zref@newlabel{reference-\d+}{\\posx{(\d+)}\\posy{(\d+)}}'),
            # 算法相关模式
            'algorithm': re.compile(r'\\zref@newlabel{algorithm}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'algorithm_caption': re.compile(r'\\zref@newlabel{algorithm caption}{\\posx{(\d+)}\\posy{(\d+)}}'),
            # 其他模式
            'column': re.compile(r'\\@LN@col{(\d+)}'),
            'line_number': re.compile(r'\\@LN{(\d+)}{(\d+)}'),
            'text_id': re.compile(r'\\zref@newlabel{text-(\d+)}{\\posx{(\d+)}\\posy{(\d+)}}'),
            'line_info': re.compile(r'\\newlabel{line-(\d+)}{{page=(\d+),\s*type=([^,]+),\s*line=\s*on input line (\d+),\s*linewidth=([\d.]+)pt,\s*textwidth=([\d.]+)pt,\s*columnwidth=([\d.]+)pt}}')
        }
        
        # 为每个block元素创建专门的pattern
        self.block_patterns = {
            element: re.compile(rf'\\zref@newlabel{{{element}}}{{(?:\\default{{[^}}]*}})?\\page{{(\d+)}}[^}}]*}}')
            for element in self.block_elements
        }
        
        # 元信息模式
        self.meta_patterns = {
            'column_width': re.compile(r'\\newlabel{columnwidth}{{([\d.]+)pt}}'),
            'text_width': re.compile(r'\\newlabel{textwidth}{{([\d.]+)pt}}'),
            'line_height': re.compile(r'\\newlabel{lineheight}{{([\d.]+)pt}}'),
            'line_width': re.compile(r'\\newlabel{linewidth}{{([\d.]+)pt}}'),
            'text_height': re.compile(r'\\newlabel{textheight}{{([\d.]+)pt}}'),
            'paper_height': re.compile(r'\\newlabel{paperheight}{{([\d.]+)pt}}'),
            'head_sep': re.compile(r'\\newlabel{headsep}{{([\d.]+)pt}}'),
            'foot_skip': re.compile(r'\\newlabel{footskip}{{([\d.]+)pt}}')
        }
        
        # 存储处理结果
        self.text_elements: List[TextElement] = []
        self.block_elements: List[BlockElement] = []
        self.meta_info: Dict = {}
        self.current_column = 1
        self.current_page = 1
        self.lines = []  # 存储文件的所有行
        self.current_line_id = 0  # 添加全局line_id计数器
        
    def _find_page_number(self, line_number: int) -> int:
        """查找指定行附近的页号标记"""
        search_range = 5  # 向上和向下查找的行数
        
        # 向上查找
        start_line = max(0, line_number - search_range - 1)
        for i in range(line_number - 1, start_line, -1):
            line = self.lines[i]
            match = self.patterns['line_number'].search(line)
            if match:
                _, page_zero_based = map(int, match.groups())
                return page_zero_based + 1
                
        # 向下查找
        end_line = min(len(self.lines), line_number + search_range)
        for i in range(line_number, end_line):
            line = self.lines[i]
            match = self.patterns['line_number'].search(line)
            if match:
                _, page_zero_based = map(int, match.groups())
                return page_zero_based + 1
                
        # 如果没找到，返回当前页号
        return self.current_page


    """
    优化目前的逻辑，修改为：
    1. 检查换栏换页位置的line元素；
    2. 如果aux中，这个line上面一行是\@LN{数字}{数字}，就不需要修正；
    3. 如果上面一行不是这个LN，需要修正页号栏号坐标，基于前一个line修正
    """
    def _should_adjust_coordinates(self, line_idx: int) -> Tuple[bool, Optional[TextElement]]:
        """检查是否需要调整坐标
        
        Args:
            line_idx: 当前行的索引
            
        Returns:
            (需要调整, 上一个text元素)
        """
        # 获取上一个text-line元素
        last_text = None
        for elem in reversed(self.text_elements):
            if elem.element_type == 'line':
                last_text = elem
                break
                
        if not last_text:
            return False, None
            
        # 检查当前行的上一行是否是LN标记
        if line_idx > 0:
            prev_line = self.lines[line_idx - 1]
            ln_match = self.patterns['line_number'].search(prev_line)
            if ln_match:
                # 检查下一行是否包含line信息
                if line_idx + 1 < len(self.lines):
                    next_line = self.lines[line_idx + 1]
                    line_info_match = self.patterns['line_info'].search(next_line)
                    if line_info_match:
                        # 获取LN中的页码和line信息中的页码
                        ln_page = int(ln_match.group(2)) + 1  # LN页码是zero-based
                        line_page = int(line_info_match.group(2))
                        # 如果页码不一致，需要修正
                        if line_page != ln_page:
                            return True, last_text
                return False, None  # 如果上一行是LN标记且页码一致，不需要修正
                
        # 需要修正（继承上一个text-line的信息）
        return True, last_text
        
    def _process_line_element(self, line_number: int, x: int, y: int, 
                            element_type: str, block_type: str,
                            line_id: Optional[int] = None,
                            tex_line: Optional[int] = None,
                            line_width: Optional[float] = None,
                            text_width: Optional[float] = None,
                            column_width: Optional[float] = None) -> None:
        """处理行元素（text、list、reference的start、end、line）"""
        # 获取准确的页号
        page = self._find_page_number(line_number - 1)
        column = 1  # 默认第一列
        
        # 初始化line_info_page
        line_info_page = None
        
        # 检查是否需要调整坐标
        needs_adjustment = False
        last_text = None
        if element_type == 'line':
            needs_adjustment, last_text = self._should_adjust_coordinates(line_number - 1)
            
            # 检查下一行是否包含line信息
            if line_number < len(self.lines):
                next_line = self.lines[line_number]
                line_info_match = self.patterns['line_info'].search(next_line)
                if line_info_match:
                    line_info_page = int(line_info_match.group(2))
            
        if needs_adjustment and last_text:
            # 使用上一个text-line的信息进行调整
            column = last_text.column  # 继承上一个text-line的列号
            page = last_text.page  # 继承上一个text-line的页号
            x = last_text.x  # 继承x坐标
            y = last_text.y - int(self.meta_info.get('line_height', 0) * 65536)  # 计算下一行的y坐标
        else:
            # 根据x坐标判断实际的列号
            text_width_sp = self.meta_info.get('text_width', 0) * 65536  # 转换为sp单位
            # 如果x坐标小于文本宽度的一半，认为是第一列
            if x < text_width_sp / 2:
                column = 1
            else:
                column = 2
            # 如果有line信息中的页码，使用它
            if line_info_page is not None:
                page = line_info_page
        
        # 如果是line元素，使用全局line_id
        if element_type == 'line':
            self.current_line_id += 1
            line_id = self.current_line_id
            
        # 替换特定的block_type为text
        if block_type.lower() not in {'thebibliography', 'center'}:
            block_type = 'text'

        if block_type.lower() in {'thebibliography'}:
            block_type = 'reference'

        # if block_type.lower() in {'center'}:
        #     block_type = 'heading'
        
        self.text_elements.append(TextElement(
            line_number=line_number,
            x=x,
            y=y,
            column=column,
            page=page,
            element_type=element_type,
            block_type=block_type,
            line_id=line_id,
            tex_line=tex_line,
            line_width=line_width,
            text_width=text_width,
            column_width=column_width
        ))
        
    def _adjust_text_end_positions(self, text_elements: List[TextElement]) -> List[TextElement]:
        """调整text-end和其后第一个text-line的位置，直接交换元素顺序
        
        Args:
            text_elements: 文本元素列表
            
        Returns:
            处理后的文本元素列表
        """
        # 按行号排序
        text_elements.sort(key=lambda x: x.line_number)
        
        i = 0
        while i < len(text_elements):
            current = text_elements[i]
            
            # 如果当前是text-end
            if current.element_type == 'end' and current.block_type == 'text':
                # 向后查找第一个text-line
                next_line_idx = None
                for j in range(i + 1, len(text_elements)):
                    if text_elements[j].element_type == 'line' and text_elements[j].block_type == 'text':
                        next_line_idx = j
                        break
                
                # 如果找到了text-line，将其移到text-end之前
                if next_line_idx is not None:
                    # 保存text-line
                    line_elem = text_elements[next_line_idx]
                    # 删除原位置的text-line
                    text_elements.pop(next_line_idx)
                    # 在text-end之前插入text-line
                    text_elements.insert(i, line_elem)
                    i += 2  # 跳过已处理的两个元素
                    continue
            
            i += 1
            
        return text_elements
        
    def _adjust_reference_block_types(self, text_elements: List[TextElement]) -> List[TextElement]:
        """修正 reference 块内的 text-line 的 block_type
        
        Args:
            text_elements: 文本元素列表
            
        Returns:
            处理后的文本元素列表
        """
        # 按行号排序
        text_elements.sort(key=lambda x: x.line_number)
        
        # 标记当前是否在 reference 块内
        in_reference = False
        
        # 遍历所有元素
        for elem in text_elements:
            if elem.element_type == 'start' and elem.block_type == 'reference':
                in_reference = True
            elif elem.element_type == 'end' and elem.block_type == 'reference':
                in_reference = False
            elif in_reference and elem.element_type == 'line' and elem.block_type == 'text':
                # 如果在 reference 块内，且是 text-line，修改其 block_type
                elem.block_type = 'reference'
                
        return text_elements
        
    def _adjust_list_block_types(self, text_elements: List[TextElement]) -> List[TextElement]:
        """修正 list 块内的 text-line 的 block_type 和 element_type
        
        Args:
            text_elements: 文本元素列表
            
        Returns:
            处理后的文本元素列表
        """
        # 按行号排序
        text_elements.sort(key=lambda x: x.line_number)
        
        # 标记当前是否在 list 块内
        in_list = False
        
        # 遍历所有元素
        for elem in text_elements:
            if elem.element_type == 'start' and elem.block_type == 'list':
                in_list = True
            elif elem.element_type == 'end' and elem.block_type == 'list':
                in_list = False
            elif in_list and elem.element_type == 'line' and elem.block_type == 'text':
                # 如果在 list 块内，且是 text-line，修改其 block_type 和 element_type
                elem.block_type = 'list'
                
        return text_elements
        
    def _fix_text_end_line_order(self, elements: List[Dict]) -> List[Dict]:
        """确保 text-end 和其后的 text-line 顺序正确，只交换它们的 y 坐标
        
        Args:
            elements: 文本元素列表（已转换为字典格式）
            
        Returns:
            修正后的元素列表
        """
        i = 0
        while i < len(elements) - 1:  # -1 因为我们需要看下一个元素
            current = elements[i]
            next_elem = elements[i + 1]
            
            # 如果当前是 text-end，下一个是 text-line
            if (current.get('element_type') == 'end' and current.get('block_type') == 'text' and
                next_elem.get('element_type') == 'line' and next_elem.get('block_type') == 'text'):
                # 只交换 y 坐标
                current_y = current['y']
                current['y'] = next_elem['y']
                next_elem['y'] = current_y
                
                # 交换元素位置
                elements[i], elements[i + 1] = elements[i + 1], elements[i]
                i += 2
                continue
            
            i += 1
            
        return elements
        
    def _remove_heading_first_lines(self, text_elements: List[TextElement], block_elements: List[BlockElement]) -> List[TextElement]:
        """删除每个heading元素后的第一个line元素
        
        Args:
            text_elements: 文本元素列表
            block_elements: 块级元素列表
            
        Returns:
            处理后的文本元素列表
        """
        # 获取所有heading元素的行号
        heading_lines = set()
        for block in block_elements:
            if block.element_type == 'heading':
                heading_lines.add(block.line_number)
        
        # 按行号排序text元素
        text_elements.sort(key=lambda x: x.line_number)
        
        # 标记需要删除的元素
        to_remove = set()
        for heading_line in heading_lines:
            # 找到heading后的第一个line元素
            for i, elem in enumerate(text_elements):
                if (elem.line_number > heading_line and 
                    elem.element_type == 'line'):
                    to_remove.add(i)
                    break
        
        # 删除标记的元素
        return [elem for i, elem in enumerate(text_elements) if i not in to_remove]
        
    def process_file(self, aux_file: str) -> Dict:
        """处理aux文件并返回JSON格式的结果"""
        with open(aux_file, 'r', encoding='utf-8') as f:
            self.lines = f.readlines()
            
        # 重置全局line_id计数器
        self.current_line_id = 0
            
        # 首先处理元信息，因为我们需要line_height来进行坐标修正
        for line in self.lines:
            for key, pattern in self.meta_patterns.items():
                match = pattern.search(line)
                if match:
                    self.meta_info[key] = float(match.group(1))
                    
        # 处理每一行
        i = 0
        while i < len(self.lines):
            line = self.lines[i]
            line_number = i + 1

            # 检查是否是text-line标记组
            text_id_match = self.patterns['text_id'].search(line)
            if text_id_match:
                line_id = int(text_id_match.group(1))
                x = int(text_id_match.group(2))
                y = int(text_id_match.group(3))
                
                # 查找下一行的line信息
                if i + 1 < len(self.lines):
                    line_info_match = self.patterns['line_info'].search(self.lines[i + 1])
                    if line_info_match:
                        # 解析line信息
                        _, page, block_type, tex_line, line_width, text_width, column_width = line_info_match.groups()
                        tex_line = int(tex_line)
                        
                        # 转换宽度值（已确保存在）
                        line_width = float(line_width)
                        text_width = float(text_width)
                        column_width = float(column_width)
                        
                        # 处理line元素，直接使用aux中的block_type
                        self._process_line_element(
                            line_number=line_number,
                            x=x,
                            y=y,
                            element_type='line',
                            block_type=block_type.lower(),  # 转换为小写以保持一致性
                            line_id=line_id,
                            tex_line=tex_line,
                            line_width=line_width,
                            text_width=text_width,
                            column_width=column_width
                        )
                        i += 2  # 跳过已处理的两行
                        continue
                    
            # 处理页号变化
            page_match = self.patterns['page'].search(line)
            if page_match:
                element_name, _, page = page_match.groups()
                if page:
                    self.current_page = int(page)
                    
            # 处理栏号变化
            col_match = self.patterns['column'].search(line)
            if col_match:
                self.current_column = int(col_match.group(1))
                
            # 处理文本元素
            for block_type in ['text', 'list', 'ref']:
                # 处理start标记
                start_match = self.patterns[f'{block_type}_start'].search(line)
                if start_match:
                    x, y = map(int, start_match.groups())
                    self._process_line_element(line_number, x, y, 'start', 
                                            'reference' if block_type == 'ref' else block_type)
                    continue
                    
                # 处理end标记
                end_match = self.patterns[f'{block_type}_end'].search(line)
                if end_match:
                    x, y = map(int, end_match.groups())
                    self._process_line_element(line_number, x, y, 'end',
                                            'reference' if block_type == 'ref' else block_type)
                    continue
                    
                # 处理line标记
                line_match = self.patterns[f'{block_type}_line'].search(line)
                if line_match:
                    x, y = map(int, line_match.groups())
                    self._process_line_element(line_number, x, y, 'line',
                                            'reference' if block_type == 'ref' else block_type)
                    continue
                    
            # 处理块级元素
            for element_type, pattern in self.block_patterns.items():
                match = pattern.search(line)
                if match:
                    # 获取页号
                    page = int(match.group(1)) if match.group(1) else self.current_page
                    
                    block = BlockElement(
                        line_number=line_number,
                        element_type=element_type,
                        page=page  # 使用从pattern中提取的页号
                    )
                    
                    # 向上查找相关信息
                    search_range = 20  # 设置向上查找的最大行数
                    start_line = max(0, line_number - search_range - 1)
                    
                    for prev_line in reversed(self.lines[start_line:line_number-1]):
                        base_match = self.patterns['base'].search(prev_line)
                        if base_match and block.base_x is None:
                            block.base_x, block.base_y = map(int, base_match.groups())
                            
                        width_match = self.patterns['width'].search(prev_line)
                        if width_match and block.width is None:
                            block.width = float(width_match.group(1))
                            
                        height_match = self.patterns['height'].search(prev_line)
                        if height_match and block.height is None:
                            block.height = float(height_match.group(1))
                            
                        depth_match = self.patterns['depth'].search(prev_line)
                        if depth_match and block.depth is None:
                            block.depth = float(depth_match.group(1))
                            
                        if all([block.base_x, block.width, block.height, block.depth is not None]):
                            break
                            
                    self.block_elements.append(block)
                    
            i += 1
        
        # 调整text-end和下一个text-line的位置
        self.text_elements = self._adjust_text_end_positions(self.text_elements)
        
        # 修正reference块内的text-line的block_type
        self.text_elements = self._adjust_reference_block_types(self.text_elements)
        
        # 修正list块内的text-line的block_type
        self.text_elements = self._adjust_list_block_types(self.text_elements)
        
        # 删除heading后的第一个line元素
        self.text_elements = self._remove_heading_first_lines(self.text_elements, self.block_elements)
        
        # 构建结果前先转换为字典列表
        text_elements_dict = [asdict(elem) for elem in self.text_elements]
        
        # 修正 text-end 和 text-line 的顺序
        text_elements_dict = self._fix_text_end_line_order(text_elements_dict)
        
        # 构建最终结果
        result = {
            'meta': self.meta_info,
            'text_elements': text_elements_dict,
            'block_elements': [asdict(elem) for elem in self.block_elements]
        }
        
        return result
        
    def _process_final_json(self, result: Dict) -> Dict:
        """处理最终的JSON输出，包括删除abstract前的table元素和过滤元素类型
        
        Args:
            result: 原始结果字典
            
        Returns:
            处理后的结果字典
        """
        # 允许的元素类型列表
        allowed_types = {
            'title', 'abstract', 'heading', 'text', 'reference', 'figure', 'table',
            'figure caption', 'table caption', 'footnote', 'math',
            'referee', 'textblock', 'date', 'logo', 'signature', 'author'
        }
        
        # 找到abstract的位置
        abstract_pos = None
        for i, block in enumerate(result['block_elements']):
            if block['element_type'] == 'abstract':
                abstract_pos = block['line_number']
                break
        
        # 过滤block_elements
        filtered_blocks = []
        for block in result['block_elements']:
            # 只保留允许的元素类型
            if block['element_type'] in allowed_types:
                # 如果是table元素且abstract_pos存在，检查是否在abstract之前
                if block['element_type'] == 'table' and abstract_pos:
                    if block['line_number'] > abstract_pos:
                        filtered_blocks.append(block)
                else:
                    filtered_blocks.append(block)
        
        # 过滤text_elements
        filtered_texts = []
        for text in result['text_elements']:
            # 对于text元素，我们检查block_type
            if text['block_type'] in allowed_types:
                # 如果是table相关元素且abstract_pos存在，检查是否在abstract之前
                if text['block_type'] == 'table' and abstract_pos:
                    if text['line_number'] > abstract_pos:
                        filtered_texts.append(text)
                else:
                    filtered_texts.append(text)
        
        # 更新结果字典
        result['block_elements'] = filtered_blocks
        result['text_elements'] = filtered_texts
        
        return result
        
    def save_to_json(self, aux_file: str, output_file: str) -> None:
        """处理aux文件并保存为JSON格式"""
        result = self.process_file(aux_file)
        
        # 应用最终处理
        result = self._process_final_json(result)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            
def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Parse LaTeX AUX file into structured JSON')
    parser.add_argument('aux_file', help='AUX file path')
    parser.add_argument('output_file', help='Output JSON file path')
    
    args = parser.parse_args()
    
    preprocessor = AuxPreprocessor()
    preprocessor.save_to_json(args.aux_file, args.output_file)
    print(f'Preprocessing complete. Saved to: {args.output_file}')
    
if __name__ == '__main__':
    main() 