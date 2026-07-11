"""Merge adjacent text lines into paragraph-level layout elements.

Author: Feijiang Han
Copyright (c) 2026
"""

import json
import argparse
from typing import Dict, List
from collections import defaultdict

class TextMerger:
    """合并文本行的类"""
    
    def __init__(self):
        self.data = None
        self.line_height = None
        
    def _should_merge_boxes(self, box1: Dict, box2: Dict, merge_threshold: float, all_elements: List[Dict]) -> bool:
        """判断两个文本框是否应该合并
        
        Args:
            box1: 第一个文本框
            box2: 第二个文本框
            merge_threshold: 合并阈值（行高的1.5倍）
            all_elements: 当前页面的所有元素，用于检查连续性
            
        Returns:
            是否应该合并
        """
        # 确保两个框在同一列和同一页
        if box1.get('column') != box2.get('column') or box1.get('page') != box2.get('page'):
            return False
            
        # 确保类型相同
        if box1.get('type') != box2.get('type'):
            return False
            
        # 计算垂直距离（box1的底部到box2的顶部）
        vertical_distance = abs(box1['bbox'][3] - box2['bbox'][1])
        
        # 如果距离大于阈值，不能合并
        if vertical_distance > merge_threshold:
            return False

        # 在原始元素列表中找到两个框的位置
        box1_idx = all_elements.index(box1)
        box2_idx = all_elements.index(box2)
        
        # 如果两个框是相邻的，直接允许合并
        if abs(box1_idx - box2_idx) == 1:
            return True
            
        # 如果两个框不相邻，但垂直距离小于一个行高，检查中间是否有其他文本
        if vertical_distance <= self.line_height:
            # 获取两个框之间的所有元素
            start_idx = min(box1_idx, box2_idx)
            end_idx = max(box1_idx, box2_idx)
            between_elements = all_elements[start_idx + 1:end_idx]
            
            # 检查中间的元素是否都不是文本类型
            for elem in between_elements:
                if elem.get('type') in {'text', 'reference'}:
                    return False
            return True
                
        return False
        
    def _merge_boxes(self, boxes: List[Dict]) -> Dict:
        """合并多个文本框为一个
        
        Args:
            boxes: 要合并的文本框列表
            
        Returns:
            合并后的文本框
        """
        if not boxes:
            return None
            
        # 按y坐标排序（从上到下）
        boxes.sort(key=lambda x: x['bbox'][1], reverse=True)
        
        first_box = boxes[0]
        last_box = boxes[-1]
        
        # 创建合并后的文本框
        merged_box = {
            'type': first_box.get('type'),
            'bbox': [
                min(box['bbox'][0] for box in boxes),  # 最小x1
                first_box['bbox'][1],                  # 最上面的y1
                max(box['bbox'][2] for box in boxes),  # 最大x2
                last_box['bbox'][3]                    # 最下面的y2
            ],
            'page': first_box.get('page'),
            'start_line': min(box.get('start_line', float('inf')) for box in boxes),
            'end_line': max(box.get('end_line', 0) for box in boxes),
            'tex_line': first_box.get('tex_line'),
            'debug': {
                'merged_count': len(boxes),
                'original_line_numbers': [box.get('start_line') for box in boxes],
                'original_boxes': [box['bbox'] for box in boxes]
            }
        }
        
        # 只有在所有框都有column时才添加column字段
        if all('column' in box for box in boxes):
            merged_box['column'] = first_box['column']
            
        return merged_box
        
    def _merge_text_elements(self, elements: List[Dict]) -> List[Dict]:
        """合并文本元素，包括相同tex_line的和相邻的文本框
        
        Args:
            elements: 当前页面的所有元素列表
            
        Returns:
            合并后的元素列表
        """
        # 计算合并阈值（行高的1.5倍）
        merge_threshold = self.line_height * 2.5 if self.line_height else float('inf')
        
        # 按页面和列分组处理元素
        elements_by_page_column = defaultdict(list)
        other_elements = []
        
        # 分离可合并元素和其他元素
        for elem in elements:
            if elem['type'] in {'text', 'reference'}:
                key = (elem['page'], elem.get('column'))
                elements_by_page_column[key].append(elem)
            else:
                other_elements.append(elem)
        
        # 处理每个页面和列的元素
        merged_elements = []
        for (page, column), group_elements in elements_by_page_column.items():
            # 按原始顺序处理元素
            current_group = [group_elements[0]]
            
            for i in range(1, len(group_elements)):
                current = current_group[-1]
                next_elem = group_elements[i]
                
                # 检查是否应该合并
                if self._should_merge_boxes(current, next_elem, merge_threshold, elements):
                    current_group.append(next_elem)
                else:
                    # 合并当前组并开始新的组
                    merged = self._merge_boxes(current_group)
                    if merged:
                        merged_elements.append(merged)
                    current_group = [next_elem]
            
            # 处理最后一组
            if current_group:
                merged = self._merge_boxes(current_group)
                if merged:
                    merged_elements.append(merged)
        
        # 合并所有元素并按原始顺序排序
        all_elements = merged_elements + other_elements
        all_elements.sort(key=lambda x: x.get('start_line', float('inf')))
        
        # 重新分配order
        for i, elem in enumerate(all_elements, 1):
            elem['order'] = i
        
        return all_elements
        
    def _is_box_nested(self, outer_box: Dict, inner_box: Dict) -> bool:
        """检查一个框是否嵌套在另一个框内
        
        Args:
            outer_box: 外部框
            inner_box: 内部框
            
        Returns:
            是否嵌套
        """
        # 确保在同一页
        if outer_box['page'] != inner_box['page']:
            return False
            
        # 检查类型组合是否需要处理嵌套关系
        valid_nesting_pairs = {
            ('figure caption', 'figure'),  # caption中的figure应该被删除
            ('text', 'text'),
            ('text', 'table'),
            ('text', 'footnote'),
            ('text', 'figure'),
            ('heading', 'figure'),
            ('title', 'figure'),
            ('abstract', 'figure'),
            ('table caption', 'figure'),
            ('heading', 'figure'),
            ('table', 'table'),
            ('figure', 'figure'),
        }
        type_pair = (outer_box['type'], inner_box['type'])
        if type_pair not in valid_nesting_pairs:
            return False
            
        # 获取边界框坐标
        outer_x1, outer_y1, outer_x2, outer_y2 = outer_box['bbox']
        inner_x1, inner_y1, inner_x2, inner_y2 = inner_box['bbox']
        
        tolerance = 1.1
        # 检查是否满足嵌套条件：
        # 内部框的x1比外部框大；y1比外部框小；x2比外部框小；y2比外部框大
        return (inner_x1 > outer_x1 and
                inner_y1 < outer_y1*tolerance and
                inner_x2 < outer_x2*tolerance and
                inner_y2 > outer_y2)
    
    def _remove_nested_boxes(self, elements: List[Dict]) -> List[Dict]:
        """删除嵌套的框
        
        Args:
            elements: 页面元素列表
            
        Returns:
            处理后的元素列表
        """
        # 按页面分组
        elements_by_page = defaultdict(list)
        for elem in elements:
            elements_by_page[elem['page']].append(elem)
        
        # 处理每个页面
        result_elements = []
        nested_count = 0
        
        for page, page_elements in elements_by_page.items():
            # 按面积从大到小排序，这样外部框会先被处理
            page_elements.sort(key=lambda x: ((x['bbox'][2] - x['bbox'][0]) * 
                                           (x['bbox'][1] - x['bbox'][3])), 
                             reverse=True)
            
            # 检查嵌套
            to_remove = set()
            for i, box1 in enumerate(page_elements):
                if i in to_remove:
                    continue
                for j, box2 in enumerate(page_elements[i+1:], i+1):
                    if j in to_remove:
                        continue
                    if self._is_box_nested(box1, box2):
                        to_remove.add(j)
                        nested_count += 1
                        print(f"Removed nested box on page {box2['page']}: {box1['type']} > {box2['type']}")
            
            # 添加未被删除的元素
            for i, elem in enumerate(page_elements):
                if i not in to_remove:
                    result_elements.append(elem)
        
        # 重新排序
        result_elements.sort(key=lambda x: (x.get('start_line', float('inf')), 
                                         x.get('end_line', float('inf'))))
        
        # 重新分配order
        for i, elem in enumerate(result_elements, 1):
            elem['order'] = i
        
        if nested_count > 0:
            print(f"Removed {nested_count} nested boxes")
        
        return result_elements
    
    def process_file(self, input_file: str) -> Dict:
        """处理输入的JSON文件
        
        Args:
            input_file: 输入JSON文件的路径
            
        Returns:
            处理后的数据字典
        """
        # 读取输入文件
        with open(input_file, 'r', encoding='utf-8') as f:
            self.data = json.load(f)
        
        # 获取行高信息
        self.line_height = self.data.get('meta', {}).get('line_height', None)
        if self.line_height:
            # 将pt转换为和bbox相同的单位（通常是sp）
            self.line_height = self.line_height * 65536
        
        # 处理每一页的元素
        for page in self.data['elements']:
            elements = self.data['elements'][page]
            # 首先合并文本元素
            merged_elements = self._merge_text_elements(elements)
            # 然后删除嵌套框
            self.data['elements'][page] = self._remove_nested_boxes(merged_elements)
            
            # 对当前页的元素重新从1开始编号
            for i, elem in enumerate(self.data['elements'][page], 1):
                elem['order'] = i
        
        return self.data
        
    def save_to_json(self, output_file: str) -> None:
        """保存处理后的数据到JSON文件
        
        Args:
            output_file: 输出JSON文件的路径
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
            
def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Merge adjacent text layout elements')
    parser.add_argument('input_file', help='Input JSON file path')
    parser.add_argument('output_file', help='Output JSON file path')
    
    args = parser.parse_args()
    
    merger = TextMerger()
    merger.process_file(args.input_file)
    merger.save_to_json(args.output_file)
    print(f'Merge complete. Saved to: {args.output_file}')
    
if __name__ == '__main__':
    main() 