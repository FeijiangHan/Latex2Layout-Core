"""Visualize layout bounding boxes overlaid on compiled PDF pages.

Author: Feijiang Han
Copyright (c) 2026
"""

import json
import os
from pathlib import Path
from typing import Dict, List

import fitz
import matplotlib
import matplotlib.patches as patches
import matplotlib.pyplot as plt

matplotlib.use('Agg')


class BBoxVisualizer:
    def __init__(self, dpi: int = 72):
        self.dpi = dpi
        self.colors = {
            'title': '#FF4B4B',
            'author': '#4B7BFF',
            'abstract': '#4BC6FF',
            'heading': '#4BFF4B',
            'footnote': '#B4FF4B',
            'figure': '#FF4BFF',
            'table': '#FFB44B',
            'figure caption': '#4BFFFF',
            'table caption': '#FF4B7B',
            'math': '#7B4BFF',
            'text': '#808080',
            'reference': '#A0522D',
            'algorithm': '#8B008B',
            'algorithm caption': '#9932CC',
            'referee': '#228B22',
            'textblock': '#808080',
            'date': '#4682B4',
            'logo': '#FF69B4',
            'signature': '#8B4513',
        }
        self.temp_dir = Path(__file__).parent / "temp"
        os.makedirs(self.temp_dir, exist_ok=True)
        matplotlib.rcParams['savefig.directory'] = str(self.temp_dir)

    def sp_to_pt(self, sp: int) -> float:
        return sp / 65536

    def convert_bbox_to_pixels(self, bbox: List[int], page_height_pt: float) -> List[float]:
        x1_pt = self.sp_to_pt(bbox[0])
        y1_pt = self.sp_to_pt(bbox[1])
        x2_pt = self.sp_to_pt(bbox[2])
        y2_pt = self.sp_to_pt(bbox[3])

        y1_pdf = page_height_pt - y1_pt
        y2_pdf = page_height_pt - y2_pt
        y_min = min(y1_pdf, y2_pdf)
        y_max = max(y1_pdf, y2_pdf)

        scale = self.dpi / 72.0
        return [x1_pt * scale, y_min * scale, x2_pt * scale, y_max * scale]

    def visualize_bboxes(self, pdf_path: str, json_path: str, output_dir: str = None) -> None:
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        if not os.path.exists(json_path):
            raise FileNotFoundError(f"JSON file not found: {json_path}")

        if output_dir is None:
            output_dir = str(Path(pdf_path).parent / "bbox_visualization")
        os.makedirs(output_dir, exist_ok=True)

        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        pdf_document = fitz.open(pdf_path)

        try:
            for page_num, elements in data['elements'].items():
                page_idx = int(page_num) - 1
                if page_idx >= len(pdf_document):
                    print(f"Warning: page {page_num} not found in PDF")
                    continue

                page = pdf_document[page_idx]
                width_pt = page.rect.width
                height_pt = page.rect.height

                zoom = self.dpi / 72.0
                matrix = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=matrix)
                img_data = pix.tobytes("png")

                temp_png = self.temp_dir / f"temp_page_{page_num}.png"
                with open(temp_png, 'wb') as f:
                    f.write(img_data)

                img = plt.imread(str(temp_png))
                fig, ax = plt.subplots(figsize=(width_pt / 72 * zoom, height_pt / 72 * zoom))
                ax.imshow(img)

                for element in elements:
                    element_type = element['type']
                    bbox = element['bbox']
                    order = element.get('order', 0)
                    bbox_px = self.convert_bbox_to_pixels(bbox, height_pt)
                    color = self.colors.get(element_type, '#808080')

                    width = bbox_px[2] - bbox_px[0]
                    height = bbox_px[3] - bbox_px[1]
                    rect = patches.Rectangle(
                        (bbox_px[0], bbox_px[1]),
                        width,
                        height,
                        linewidth=2,
                        edgecolor=color,
                        facecolor=color,
                        alpha=0.4,
                    )
                    ax.add_patch(rect)
                    plt.text(
                        bbox_px[0],
                        bbox_px[1] - 5,
                        f"{element_type}-{order}",
                        color='white',
                        fontsize=8,
                        fontweight='bold',
                        bbox=dict(
                            facecolor=color,
                            alpha=0.7,
                            edgecolor='none',
                            boxstyle='round,pad=0.5',
                        ),
                    )

                plt.axis('off')
                plt.tight_layout(pad=0)
                output_path = os.path.join(output_dir, f"page_{page_num}_bbox.png")
                plt.savefig(output_path, dpi=200, bbox_inches='tight', pad_inches=0)
                plt.close()
                temp_png.unlink()
                print(f"Saved visualization for page {page_num}: {output_path}")
        finally:
            pdf_document.close()
            if self.temp_dir.exists():
                for file in self.temp_dir.glob("*"):
                    file.unlink()
                self.temp_dir.rmdir()


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Visualize layout bounding boxes on PDF pages')
    parser.add_argument('pdf_file', help='Input PDF file')
    parser.add_argument('json_file', help='Input JSON file with bbox layout')
    parser.add_argument('--output-dir', help='Output directory for visualization images')
    parser.add_argument('--dpi', type=int, default=72, help='Rendering DPI')
    args = parser.parse_args()

    visualizer = BBoxVisualizer(dpi=args.dpi)
    visualizer.visualize_bboxes(args.pdf_file, args.json_file, args.output_dir)


if __name__ == "__main__":
    main()
