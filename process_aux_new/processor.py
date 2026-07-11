"""Compute layout bboxes and reading order from preprocessed JSON.

Author: Feijiang Han
Copyright (c) 2026
"""

import json
import argparse
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict
from pathlib import Path

class JsonProcessor:
    """处理预处理后的JSON文件的主类"""
    
    def __init__(self):
        self.meta_info = None
        self.results = None
        self.fbox_elements = set()  # 初始化为空集合，将在处理数据时填充
        
    def _extract_element_types(self, data: Dict) -> Set[str]:
        """从输入数据中提取所有块级元素类型
        
        Args:
            data: 输入的JSON数据
            
        Returns:
            所有块级元素类型的集合
        """
        element_types = set()
        if 'block_elements' in data:
            for elem in data['block_elements']:
                if 'element_type' in elem:
                    element_types.add(elem['element_type'])
        return element_types
        
    def pt_to_sp(self, pt: float) -> int:
        """将pt单位转换为sp单位"""
        return int(pt * 65536)
        
    def process_text_elements(self, text_elements: List[Dict]) -> Dict[int, List[Dict]]:
        """处理文本元素，直接处理所有line元素
        
        Args:
            text_elements: 预处理JSON中的text_elements列表
            
        Returns:
            按页码组织的文本元素字典
        """
        result_elements = defaultdict(list)
        debug_info = []  # 用于存储调试信息
        
        # 只处理line元素
        line_elements = [elem for elem in text_elements if elem['element_type'] == 'line']
        
        # 按行号排序
        line_elements.sort(key=lambda x: x['line_number'])
        
        # 处理每个line元素
        current_lines = []
        current_page = line_elements[0]['page'] if line_elements else 1
        current_column = line_elements[0]['column'] if line_elements else 1
        
        for i, line in enumerate(line_elements):
            # 检查是否换栏或换页
            if current_lines and (line['page'] != current_page or line['column'] != current_column):
                # 为之前收集的lines创建boxes
                for prev_line in current_lines:
                    x1 = prev_line['x']
                    y2 = prev_line['y']
                    # 使用每个line自己的line_width，如果没有则回退到column_width
                    width = prev_line.get('column_width')
                    if width is not None:
                        x2 = x1 + self.pt_to_sp(width)
                    else:
                        x2 = x1 + self.pt_to_sp(self.meta_info['column_width'])
                    y1 = y2 + self.pt_to_sp(self.meta_info['line_height'])
                    
                    element = {
                        'type': prev_line['block_type'],
                        'bbox': [x1, y1, x2, y2],
                        'page': prev_line['page'],
                        'column': prev_line['column'],
                        'start_line': prev_line['line_number'],
                        'end_line': prev_line['line_number'],
                        'tex_line': prev_line.get('tex_line'),  # 添加tex_line字段
                        'debug': {
                            'line_number': prev_line['line_number'],
                            'lines_count': 1,
                            'page': prev_line['page'],
                            'column': prev_line['column'],
                            'line_width': width  # 添加line_width到调试信息
                        }
                    }
                    result_elements[prev_line['page']].append(element)
                current_lines = []
                current_page = line['page']
                current_column = line['column']
            
            current_lines.append(line)
            
            # 如果是最后一个元素，处理剩余的lines
            if i == len(line_elements) - 1:
                for last_line in current_lines:
                    x1 = last_line['x']
                    y2 = last_line['y']
                    # 使用每个line自己的line_width，如果没有则回退到column_width
                    width = last_line.get('column_width')
                    if width is not None:
                        x2 = x1 + self.pt_to_sp(width)
                    else:
                        x2 = x1 + self.pt_to_sp(self.meta_info['column_width'])
                    y1 = y2 + self.pt_to_sp(self.meta_info['line_height'])
                    
                    element = {
                        'type': last_line['block_type'],
                        'bbox': [x1, y1, x2, y2],
                        'page': last_line['page'],
                        'column': last_line['column'],
                        'start_line': last_line['line_number'],
                        'end_line': last_line['line_number'],
                        'tex_line': last_line.get('tex_line'),  # 添加tex_line字段
                        'debug': {
                            'line_number': last_line['line_number'],
                            'lines_count': 1,
                            'page': last_line['page'],
                            'column': last_line['column'],
                            'line_width': width  # 添加line_width到调试信息
                        }
                    }
                    result_elements[last_line['page']].append(element)
        
        # 添加调试信息
        if 'debug' not in self.results:
            self.results['debug'] = {}
        self.results['debug']['text_processing'] = debug_info
        
        return result_elements
        
    def process_block_elements(self, block_elements: List[Dict]) -> Dict[int, List[Dict]]:
        """处理块级元素（title, author, referee, textblock, date, logo, signature等）
        
        Args:
            block_elements: 预处理JSON中的block_elements列表
            
        Returns:
            按页码组织的块级元素字典
        """
        result_elements = defaultdict(list)
        
        for elem in block_elements:
            # 修改条件检查，确保所有必需字段都存在且不为 None
            required_fields = ['base_x', 'base_y', 'width', 'height', 'depth']
            if not all(field in elem and elem[field] is not None for field in required_fields):
                continue
                
            page = elem['page']
            x1 = elem['base_x']
            y1 = elem['base_y'] + self.pt_to_sp(elem['height'])
            x2 = x1 + self.pt_to_sp(elem['width'])
            y2 = elem['base_y'] - self.pt_to_sp(elem['depth'])
            
            element = {
                'type': elem['element_type'],
                'bbox': [x1, y1, x2, y2],
                'page': page,
                'base_x': elem['base_x'],
                'base_y': elem['base_y'],
                'width': elem['width'],
                'height': elem['height'],
                'depth': elem['depth'],
                'start_line': elem['line_number'],  # 添加行号用于排序
                'end_line': elem['line_number']
            }
            
            result_elements[page].append(element)
            
        return result_elements
        
    def process_file(self, json_file: str) -> None:
        """处理预处理后的JSON文件
        
        Args:
            json_file: 预处理JSON文件的路径
        """
        # 读取JSON文件
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # 从数据中提取块级元素类型
        self.fbox_elements = self._extract_element_types(data)
            
        # 保存元信息
        self.meta_info = data['meta']
        
        # 初始化结果字典
        self.results = {
            'meta': self.meta_info,
            'elements': defaultdict(list)
        }
        
        # 处理文本元素和块级元素
        text_elements = self.process_text_elements(data['text_elements'])
        block_elements = self.process_block_elements(data['block_elements'])
        
        # 合并所有元素并按页码组织
        all_pages = set(text_elements.keys()) | set(block_elements.keys())
        for page in all_pages:
            # 合并该页的所有元素
            page_elements = []
            page_elements.extend(text_elements.get(page, []))
            page_elements.extend(block_elements.get(page, []))
            
            # 按行号排序（优先使用start_line，如果相同则使用end_line）
            page_elements.sort(key=lambda x: (x['start_line'], x['end_line']))
            
            # 分配order
            for i, elem in enumerate(page_elements, 1):
                elem['order'] = i
                
            self.results['elements'][page] = page_elements
            
    def remove_text_p2_elements(self, elements_by_page: Dict[int, List[Dict]]) -> Dict[int, List[Dict]]:
        """删除由换栏导致的text-p2元素
        
        Args:
            elements_by_page: 按页码组织的元素字典
            
        Returns:
            处理后的元素字典
        """
        result = defaultdict(list)
        
        for page, elements in elements_by_page.items():
            filtered_elements = []
            for elem in elements:
                # 只保留非text-p2的元素
                if not (isinstance(elem.get('type'), str) and elem['type'].endswith('-p2') and elem['type'].startswith('text')):
                    filtered_elements.append(elem)
            
            # 重新分配order
            for i, elem in enumerate(filtered_elements, 1):
                elem['order'] = i
                
            result[page] = filtered_elements
            
        return result
        
    def remove_duplicate_elements(self, elements_by_page: Dict[int, List[Dict]]) -> Dict[int, List[Dict]]:
        """删除每一页中坐标相同的重复元素
        
        Args:
            elements_by_page: 按页码组织的元素字典
            
        Returns:
            处理后的元素字典，每页中不包含重复坐标的元素
        """
        result = defaultdict(list)
        
        for page, elements in elements_by_page.items():
            # 使用集合来跟踪已经见过的坐标
            seen_coords = set()
            unique_elements = []
            
            for elem in elements:
                # 创建坐标元组作为唯一标识
                coords = tuple(elem['bbox'])
                
                # 如果这个坐标还没见过，就保留这个元素
                if coords not in seen_coords:
                    seen_coords.add(coords)
                    unique_elements.append(elem)
            
            # 重新分配 order
            for i, elem in enumerate(unique_elements, 1):
                elem['order'] = i
                
            result[page] = unique_elements
            
        return result
        
    def process_and_save(self, json_file: str, output_file: str) -> None:
        """处理JSON文件并保存结果
        
        Args:
            json_file: 预处理JSON文件的路径
            output_file: 输出JSON文件的路径
        """
        # 检查输入文件是否存在
        json_path = Path(json_file)
        if not json_path.exists():
            raise FileNotFoundError(f"Input file not found: {json_file}")
        
        # 确保输出目录存在
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 处理文件
        self.process_file(str(json_path))
        
        # 删除text-p2元素
        self.results['elements'] = self.remove_text_p2_elements(self.results['elements'])
        
        # 删除重复坐标的元素
        self.results['elements'] = self.remove_duplicate_elements(self.results['elements'])
        
        # 保存结果
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
            
        print(f"Saved layout output to: {output_file}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Compute layout bboxes and reading order from preprocessed JSON')
    parser.add_argument('json_file', help='Preprocessed JSON file path')
    parser.add_argument('output_file', help='Output JSON file path')
    
    args = parser.parse_args()
    
    try:
        processor = JsonProcessor()
        processor.process_and_save(args.json_file, args.output_file)
        print("Processing complete.")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        exit(1)
    except Exception as e:
        print(f"Error during processing: {e}")
        exit(1)
    
if __name__ == '__main__':
    main() 