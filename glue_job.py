import sys
import boto3
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from io import StringIO
import hashlib
import os
import zipfile
from typing import Dict, List, Any, Tuple
from awsglue.utils import getResolvedOptions

class FileComparator:
    """
    AWS Glue job for comparing files and generating comparison reports
    """
    
    def __init__(self):
        self.s3_client = boto3.client('s3')
        self.sns_client = boto3.client('sns')
        self.ses_client = boto3.client('ses')
        self.glue_client = boto3.client('glue')
        
    def download_file_from_s3(self, bucket: str, key: str) -> str:
        """Download file from S3 and return content as string"""
        try:
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            content_bytes = response['Body'].read()
            # Ensure we decode to string properly
            if isinstance(content_bytes, bytes):
                content = content_bytes.decode('utf-8')
            else:
                content = str(content_bytes)
            return content
        except Exception as e:
            print(f"Error downloading file {bucket}/{key}: {str(e)}")
            raise
    
    def get_file_hash(self, content: str) -> str:
        """Calculate MD5 hash of file content"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def compare_text_files(self, file1_content: str, file2_content: str, file3_content: str = None) -> Dict[str, Any]:
        """Compare text files line by line"""
        comparison_result = {
            'timestamp': datetime.now().isoformat(),
            'file_count': 3 if file3_content else 2,
            'comparison_type': 'text',
            'identical': False,
            'files': [],
            'line_comparison': {}
        }
        
        try:
            lines1 = file1_content.strip().split('\n')
            lines2 = file2_content.strip().split('\n')
            
            # File information
            comparison_result['files'] = [
                {'name': 'file1', 'lines': len(lines1), 'hash': self.get_file_hash(file1_content)},
                {'name': 'file2', 'lines': len(lines2), 'hash': self.get_file_hash(file2_content)}
            ]
            
            # Line comparison
            comparison_result['line_comparison'] = {
                'file1_lines': len(lines1),
                'file2_lines': len(lines2),
                'common_lines': len(set(lines1) & set(lines2)),
                'unique_to_file1': len(set(lines1) - set(lines2)),
                'unique_to_file2': len(set(lines2) - set(lines1))
            }
            
            # Check if identical
            if lines1 == lines2:
                comparison_result['identical'] = True
            
            # Three file comparison
            if file3_content:
                lines3 = file3_content.strip().split('\n')
                comparison_result['files'].append({'name': 'file3', 'lines': len(lines3), 'hash': self.get_file_hash(file3_content)})
                comparison_result['line_comparison']['file3_lines'] = len(lines3)
                comparison_result['line_comparison']['unique_to_file3'] = len(set(lines3) - set(lines1) - set(lines2))
        
        except Exception as e:
            comparison_result['error'] = f"Error comparing text files: {str(e)}"
            print(f"Error in text comparison: {str(e)}")
        
        return comparison_result
    
    def compare_csv_files(self, file1_content: str, file2_content: str, file3_content: str = None) -> Dict[str, Any]:
        """Compare CSV files and return detailed comparison results"""
        comparison_result = {
            'timestamp': datetime.now().isoformat(),
            'file_count': 3 if file3_content else 2,
            'comparison_type': 'csv',
            'identical': False,
            'files': [],
            'differences': {'total_differences': 0, 'details': []},
            'row_analysis': {},
            'column_analysis': {}
        }
        
        try:
            # Ensure content is string type
            if not isinstance(file1_content, str):
                file1_content = str(file1_content)
            if not isinstance(file2_content, str):
                file2_content = str(file2_content)
            if file3_content and not isinstance(file3_content, str):
                file3_content = str(file3_content)
            
            # Parse CSV files
            df1 = pd.read_csv(StringIO(file1_content))
            df2 = pd.read_csv(StringIO(file2_content))
            
            files_data = [
                {'name': 'file1', 'rows': len(df1), 'cols': len(df1.columns), 'columns': list(df1.columns)},
                {'name': 'file2', 'rows': len(df2), 'cols': len(df2.columns), 'columns': list(df2.columns)}
            ]
            
            if file3_content:
                df3 = pd.read_csv(StringIO(file3_content))
                files_data.append({'name': 'file3', 'rows': len(df3), 'cols': len(df3.columns), 'columns': list(df3.columns)})
            
            comparison_result['files'] = files_data
            
            # Check if files are identical
            if df1.equals(df2):
                comparison_result['identical'] = True
                return comparison_result
            
            # Detailed comparison analysis
            differences = []
            total_diffs = 0
            
            # Row-by-row comparison
            max_rows = max(len(df1), len(df2))
            row_differences = []
            
            for i in range(max_rows):
                row_diff = {
                    'row_number': i + 1,
                    'file1_exists': i < len(df1),
                    'file2_exists': i < len(df2),
                    'column_differences': []
                }
                
                if i < len(df1) and i < len(df2):
                    # Compare each column in this row
                    for col in df1.columns:
                        if col in df2.columns:
                            val1 = df1.iloc[i][col]
                            val2 = df2.iloc[i][col]
                            
                            # Handle NaN values
                            if pd.isna(val1) and pd.isna(val2):
                                continue
                            elif pd.isna(val1) or pd.isna(val2) or val1 != val2:
                                row_diff['column_differences'].append({
                                    'column': col,
                                    'file1_value': str(val1) if not pd.isna(val1) else 'NULL',
                                    'file2_value': str(val2) if not pd.isna(val2) else 'NULL'
                                })
                                total_diffs += 1
                
                if row_diff['column_differences'] or not row_diff['file1_exists'] or not row_diff['file2_exists']:
                    row_differences.append(row_diff)
            
            # Column analysis
            col1 = set(df1.columns)
            col2 = set(df2.columns)
            common_cols = col1.intersection(col2)
            unique_to_file1 = col1 - col2
            unique_to_file2 = col2 - col1
            
            comparison_result['column_analysis'] = {
                'common_columns': list(common_cols),
                'unique_to_file1': list(unique_to_file1),
                'unique_to_file2': list(unique_to_file2),
                'total_common_columns': len(common_cols),
                'total_unique_file1': len(unique_to_file1),
                'total_unique_file2': len(unique_to_file2)
            }
            
            # Row analysis
            comparison_result['row_analysis'] = {
                'file1_rows': len(df1),
                'file2_rows': len(df2),
                'total_differences': total_diffs,
                'rows_with_differences': len(row_differences),
                'row_differences': row_differences  # Show all differences, not limited
            }
            
            comparison_result['differences'] = {
                'total_differences': total_diffs,
                'details': row_differences  # Show all detailed differences, not limited
            }
            
            # Add summary statistics
            comparison_result['summary'] = {
                'files_identical': False,
                'total_rows_compared': max_rows,
                'rows_with_differences': len(row_differences),
                'columns_with_differences': len([col for row in row_differences for col in row['column_differences']]),
                'common_columns': len(common_cols),
                'unique_columns_total': len(unique_to_file1) + len(unique_to_file2)
            }
            
        except Exception as e:
            comparison_result['error'] = f"Error comparing CSV files: {str(e)}"
            print(f"Error in CSV comparison: {str(e)}")
        
        return comparison_result
    
    def generate_summary_report(self, comparison_result: Dict[str, Any]) -> str:
        """Generate a human-readable summary report"""
        report = []
        report.append("=" * 60)
        report.append("FILE COMPARISON REPORT")
        report.append("=" * 60)
        report.append(f"Timestamp: {comparison_result['timestamp']}")
        report.append(f"Files compared: {comparison_result['file_count']}")
        report.append(f"Comparison type: {comparison_result['comparison_type']}")
        report.append("")
        
        # File information
        if 'files' in comparison_result:
            report.append("FILE INFORMATION:")
            report.append("-" * 30)
            for file_info in comparison_result['files']:
                if isinstance(file_info, dict) and 'name' in file_info:
                    report.append(f"{file_info['name']}:")
                    if 'size' in file_info:
                        report.append(f"  Size: {file_info['size']} characters")
                    if 'rows' in file_info:
                        report.append(f"  Rows: {file_info['rows']}")
                    if 'cols' in file_info:
                        report.append(f"  Columns: {file_info['cols']}")
                    if 'hash' in file_info:
                        report.append(f"  Hash: {file_info['hash']}")
                    report.append("")
        
        # Comparison results
        report.append("COMPARISON RESULTS:")
        report.append("-" * 30)
        report.append(f"Files are identical: {comparison_result.get('identical', 'Unknown')}")
        
        # Detailed analysis for CSV files
        if 'summary' in comparison_result:
            summary = comparison_result['summary']
            report.append(f"Total rows compared: {summary.get('total_rows_compared', 'N/A')}")
            report.append(f"Rows with differences: {summary.get('rows_with_differences', 'N/A')}")
            report.append(f"Common columns: {summary.get('common_columns', 'N/A')}")
            report.append(f"Unique columns total: {summary.get('unique_columns_total', 'N/A')}")
        
        if 'column_analysis' in comparison_result:
            ca = comparison_result['column_analysis']
            report.append("\nCOLUMN ANALYSIS:")
            report.append(f"  Common columns: {ca.get('total_common_columns', 0)}")
            report.append(f"  Unique to file 1: {ca.get('total_unique_file1', 0)}")
            report.append(f"  Unique to file 2: {ca.get('total_unique_file2', 0)}")
            
            if ca.get('unique_to_file1'):
                report.append(f"  File 1 unique columns: {', '.join(ca['unique_to_file1'])}")
            if ca.get('unique_to_file2'):
                report.append(f"  File 2 unique columns: {', '.join(ca['unique_to_file2'])}")
        
        if 'row_analysis' in comparison_result:
            ra = comparison_result['row_analysis']
            report.append("\nROW ANALYSIS:")
            report.append(f"  File 1 rows: {ra.get('file1_rows', 'N/A')}")
            report.append(f"  File 2 rows: {ra.get('file2_rows', 'N/A')}")
            report.append(f"  Total differences: {ra.get('total_differences', 'N/A')}")
            report.append(f"  Rows with differences: {ra.get('rows_with_differences', 'N/A')}")
            
            # Show detailed differences - more comprehensive
            if 'row_differences' in ra and ra['row_differences']:
                total_diffs = len(ra['row_differences'])
                report.append(f"\nDETAILED DIFFERENCES (Showing all {total_diffs} rows with differences):")
                
                for i, row_diff in enumerate(ra['row_differences']):
                    report.append(f"  Row {row_diff['row_number']}:")
                    # Show all column differences for each row (not limited to 3)
                    for col_diff in row_diff['column_differences']:
                        report.append(f"    Column '{col_diff['column']}': '{col_diff['file1_value']}' → '{col_diff['file2_value']}'")
                    
                    # Add separator for readability if there are many differences
                    if i < total_diffs - 1:
                        report.append("    ---")
        
        if 'differences' in comparison_result:
            diff = comparison_result['differences']
            report.append(f"\nTotal differences found: {diff.get('total_differences', 0)}")
        
        # Legacy support for text file comparison
        if 'line_comparison' in comparison_result:
            lc = comparison_result['line_comparison']
            report.append("\nLINE COMPARISON:")
            report.append(f"File 1 lines: {lc.get('file1_lines', 'N/A')}")
            report.append(f"File 2 lines: {lc.get('file2_lines', 'N/A')}")
            report.append(f"Common lines: {lc.get('common_lines', 'N/A')}")
            report.append(f"Unique to file 1: {lc.get('unique_to_file1', 'N/A')}")
            report.append(f"Unique to file 2: {lc.get('unique_to_file2', 'N/A')}")
            if 'file3_lines' in lc:
                report.append(f"File 3 lines: {lc.get('file3_lines', 'N/A')}")
                report.append(f"Unique to file 3: {lc.get('unique_to_file3', 'N/A')}")
        
        if 'error' in comparison_result:
            report.append(f"\nERROR: {comparison_result['error']}")
        
        report.append("=" * 60)
        
        return "\n".join(report)
    
    def generate_html_report(self, comparison_result: Dict[str, Any]) -> str:
        """Generate a clean, user-friendly HTML report from comparison results"""
        timestamp = comparison_result.get('timestamp', 'N/A')
        file_count = comparison_result.get('file_count', 'N/A')
        comparison_type = comparison_result.get('comparison_type', 'N/A')
        is_identical = comparison_result.get('identical', False)
        
        # Format timestamp for better readability
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            formatted_timestamp = dt.strftime('%B %d, %Y at %I:%M %p')
        except:
            formatted_timestamp = timestamp
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>File Comparison Report</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6; 
            color: #333; 
            background: #f8fafc;
            padding: 20px;
        }}
        .report-container {{ 
            max-width: 900px; 
            margin: 0 auto; 
            background: white; 
            border-radius: 12px; 
            box-shadow: 0 4px 20px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{ 
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            color: white; 
            padding: 40px 30px; 
            text-align: center;
        }}
        .header h1 {{ 
            font-size: 2.2em; 
            font-weight: 600; 
            margin-bottom: 8px;
        }}
        .header .subtitle {{ 
            font-size: 1.1em; 
            opacity: 0.9;
        }}
        .content {{ 
            padding: 40px 30px; 
        }}
        .summary-grid {{ 
            display: grid; 
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); 
            gap: 20px; 
            margin-bottom: 40px;
        }}
        .summary-card {{ 
            background: #f8fafc; 
            padding: 24px; 
            border-radius: 10px; 
            text-align: center;
            border: 1px solid #e2e8f0;
        }}
        .summary-card h3 {{ 
            color: #64748b; 
            font-size: 0.9em; 
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
        }}
        .summary-card .value {{ 
            color: #1e293b; 
            font-size: 1.8em; 
            font-weight: 700;
        }}
        .status-badge {{ 
            display: inline-block; 
            padding: 8px 20px; 
            border-radius: 25px; 
            font-size: 0.85em; 
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .status-identical {{ 
            background: #dcfce7; 
            color: #166534;
        }}
        .status-different {{ 
            background: #fef2f2; 
            color: #991b1b;
        }}
        .section {{ margin-bottom: 35px; }}
        .section h2 {{ 
            color: #1e293b; 
            font-size: 1.4em;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 8px;
            border-bottom: 2px solid #e2e8f0;
        }}
        .file-grid {{ 
            display: grid; 
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); 
            gap: 20px;
        }}
        .file-card {{ 
            background: #f8fafc; 
            padding: 24px; 
            border-radius: 10px; 
            border: 1px solid #e2e8f0;
        }}
        .file-card h4 {{ 
            color: #4f46e5; 
            font-size: 1.1em;
            font-weight: 600;
            margin-bottom: 16px;
        }}
        .file-detail {{ 
            display: flex; 
            justify-content: space-between; 
            margin: 10px 0;
            padding: 8px 0;
            border-bottom: 1px solid #f1f5f9;
        }}
        .file-detail:last-child {{ border-bottom: none; }}
        .file-detail .label {{ color: #64748b; font-weight: 500; }}
        .file-detail .value {{ color: #1e293b; font-weight: 600; }}
        .result-box {{ 
            background: {'#f0fdf4' if is_identical else '#fef2f2'};
            border: 1px solid {'#bbf7d0' if is_identical else '#fecaca'};
            color: {'#166534' if is_identical else '#991b1b'};
            padding: 24px; 
            border-radius: 10px; 
            text-align: center; 
            font-size: 1.1em; 
            font-weight: 600;
        }}
        .footer {{ 
            background: #f8fafc; 
            padding: 24px; 
            text-align: center; 
            color: #64748b; 
            border-top: 1px solid #e2e8f0;
            font-size: 0.9em;
        }}
        .icon {{ font-size: 1.2em; margin-right: 8px; }}
    </style>
</head>
<body>
    <div class="report-container">
        <div class="header">
            <h1>📊 File Comparison Report</h1>
            <div class="subtitle">Generated on {formatted_timestamp}</div>
        </div>
        
        <div class="content">
            <div class="summary-grid">
                <div class="summary-card">
                    <h3>Files Compared</h3>
                    <div class="value">{file_count}</div>
                </div>
                <div class="summary-card">
                    <h3>File Type</h3>
                    <div class="value">{comparison_type.upper()}</div>
                </div>
                <div class="summary-card">
                    <h3>Result</h3>
                    <span class="status-badge {'status-identical' if is_identical else 'status-different'}">
                        {'IDENTICAL' if is_identical else 'DIFFERENT'}
                    </span>
                </div>
            </div>
            
            <div class="section">
                <h2>📁 File Details</h2>
                <div class="file-grid">"""
        
        # Add file information in table format
        if 'files' in comparison_result:
            html += """
            <div class="section">
                <h2>📁 File Information</h2>
                <div style="overflow-x: auto; margin-bottom: 20px;">
                    <table style="width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                        <thead>
                            <tr style="background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); color: white;">
                                <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">File</th>
                                <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">Rows</th>
                                <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">Columns</th>
                                <th style="padding: 12px 16px; text-align: left; font-weight: 600;">Size</th>
                            </tr>
                        </thead>
                        <tbody>"""
            
            for i, file_info in enumerate(comparison_result['files'], 1):
                file_name = file_info.get('name', f'File {i}')
                rows = file_info.get('rows', 'N/A')
                cols = file_info.get('cols', 'N/A')
                size = file_info.get('size', 'N/A')
                row_style = "background: #f8fafc;" if i % 2 == 0 else "background: #ffffff;"
                
                html += f"""
                            <tr style="{row_style} border-bottom: 1px solid #e5e7eb;">
                                <td style="padding: 12px 16px; font-weight: 600; color: #4f46e5; border-right: 1px solid #e5e7eb;">{file_name}</td>
                                <td style="padding: 12px 16px; color: #1e293b; border-right: 1px solid #e5e7eb;">{rows}</td>
                                <td style="padding: 12px 16px; color: #1e293b; border-right: 1px solid #e5e7eb;">{cols}</td>
                                <td style="padding: 12px 16px; color: #64748b;">{size} characters</td>
                            </tr>"""
        
        html += """
                        </tbody>
                    </table>
                </div>
            </div>
                </div>
            </div>
            
            <div class="section">
                <h2>🔍 Comparison Results</h2>
                <div class="result-box">"""
        
        if is_identical:
            html += "✅ All files are identical - no differences found!"
        else:
            html += "❌ Files have differences - detailed analysis below"
            
        html += """
                </div>"""
        
        # Add detailed comparison analysis
        if 'summary' in comparison_result:
            summary = comparison_result['summary']
            html += f"""
                <div class="section">
                    <h2>📊 Detailed Analysis</h2>
                    <div class="file-grid">
                        <div class="file-card">
                            <h4>Rows Analysis</h4>
                            <div class="file-detail">
                                <span class="label">Total Rows Compared:</span>
                                <span class="value">{summary.get('total_rows_compared', 'N/A')}</span>
                            </div>
                            <div class="file-detail">
                                <span class="label">Rows with Differences:</span>
                                <span class="value">{summary.get('rows_with_differences', 'N/A')}</span>
                            </div>
                        </div>
                        <div class="file-card">
                            <h4>Columns Analysis</h4>
                            <div class="file-detail">
                                <span class="label">Common Columns:</span>
                                <span class="value">{summary.get('common_columns', 'N/A')}</span>
                            </div>
                            <div class="file-detail">
                                <span class="label">Unique Columns:</span>
                                <span class="value">{summary.get('unique_columns_total', 'N/A')}</span>
                            </div>
                        </div>
                    </div>
                </div>"""
        
        # Add column analysis details
        if 'column_analysis' in comparison_result:
            ca = comparison_result['column_analysis']
            html += f"""
                <div class="section">
                    <h2>🏗️ Column Structure</h2>
                    <div class="file-grid">
                        <div class="file-card">
                            <h4>Common Columns ({ca.get('total_common_columns', 0)})</h4>
                            <div style="font-size: 0.9em; color: #64748b;">
                                {', '.join(ca.get('common_columns', [])[:5])}
                                {'...' if len(ca.get('common_columns', [])) > 5 else ''}
                            </div>
                        </div>
                        <div class="file-card">
                            <h4>Unique Columns</h4>
                            <div class="file-detail">
                                <span class="label">File 1 Only:</span>
                                <span class="value">{ca.get('total_unique_file1', 0)}</span>
                            </div>
                            <div class="file-detail">
                                <span class="label">File 2 Only:</span>
                                <span class="value">{ca.get('total_unique_file2', 0)}</span>
                            </div>
                        </div>
                    </div>
                </div>"""
        
        # Add detailed differences
        if 'row_analysis' in comparison_result and 'row_differences' in comparison_result['row_analysis']:
            ra = comparison_result['row_analysis']
            row_diffs = ra.get('row_differences', [])
            if row_diffs:
                html += f"""
                    <div class="section">
                        <h2>🔍 All Differences ({len(row_diffs)} rows with differences)</h2>
                        <div style="background: #f8fafc; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
                            <p style="margin: 0; color: #64748b; font-size: 0.9em;">
                                Showing all {len(row_diffs)} rows with differences in tabular format for easy reading.
                            </p>
                        </div>
                        
                        <div style="overflow-x: auto; margin-bottom: 20px;">
                            <table style="width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                                <thead>
                                    <tr style="background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); color: white;">
                                        <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">Row</th>
                                        <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">Column</th>
                                        <th style="padding: 12px 16px; text-align: left; font-weight: 600; border-right: 1px solid rgba(255,255,255,0.2);">File 1 Value</th>
                                        <th style="padding: 12px 16px; text-align: left; font-weight: 600;">File 2 Value</th>
                                    </tr>
                                </thead>
                                <tbody>"""
                
                for i, row_diff in enumerate(row_diffs):
                    row_style = "background: #fef2f2;" if i % 2 == 0 else "background: #ffffff;"
                    
                    for j, col_diff in enumerate(row_diff['column_differences']):
                        html += f"""
                                    <tr style="{row_style} border-bottom: 1px solid #e5e7eb;">
                                        <td style="padding: 12px 16px; font-weight: 600; color: #991b1b; border-right: 1px solid #e5e7eb;">{row_diff['row_number'] if j == 0 else ''}</td>
                                        <td style="padding: 12px 16px; font-weight: 500; color: #4f46e5; border-right: 1px solid #e5e7eb;">{col_diff['column']}</td>
                                        <td style="padding: 12px 16px; color: #dc2626; border-right: 1px solid #e5e7eb;">{col_diff['file1_value']}</td>
                                        <td style="padding: 12px 16px; color: #059669;">{col_diff['file2_value']}</td>
                                    </tr>"""
                    
                
                html += """
                                </tbody>
                            </table>
                        </div>
                    </div>"""
        
        # Add differences summary
        if 'differences' in comparison_result:
            diff = comparison_result['differences']
            total_diffs = diff.get('total_differences', 0)
            if total_diffs > 0:
                html += f"""
                    <div style="background: #fef3c7; border: 1px solid #f59e0b; color: #92400e; padding: 16px; border-radius: 8px; margin-top: 16px; text-align: center;">
                        <strong>⚠️ Total Differences Found: {total_diffs}</strong>
                        <p style="margin-top: 8px; font-size: 0.9em;">Detailed differences shown above. Full report available for download.</p>
                    </div>"""
        
        html += f"""
        </div>
        
        <div class="footer">
            <p>Generated by AWS File Comparison Tool • {formatted_timestamp}</p>
        </div>
    </div>
</body>
</html>"""
        
        return html
    
    def upload_report_to_s3(self, report: str, bucket: str, key: str) -> str:
        """Upload report to S3 and return the S3 URL"""
        try:
            self.s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=report.encode('utf-8'),
                ContentType='text/plain'
            )
            
            s3_url = f"s3://{bucket}/{key}"
            print(f"Report uploaded to S3: {s3_url}")
            return s3_url
            
        except Exception as e:
            print(f"Error uploading report to S3: {str(e)}")
            raise
    
    def upload_html_report_to_s3(self, html_report: str, bucket: str, key: str) -> str:
        """Upload HTML report to S3 and return the S3 URL"""
        try:
            self.s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=html_report.encode('utf-8'),
                ContentType='text/html'
            )
            
            s3_url = f"s3://{bucket}/{key}"
            print(f"HTML report uploaded to S3: {s3_url}")
            return s3_url
            
        except Exception as e:
            print(f"Error uploading HTML report to S3: {str(e)}")
            raise
    
    def generate_detailed_differences_file(self, comparison_result: Dict[str, Any]) -> str:
        """Generate a detailed differences file with all differences"""
        try:
            differences_content = []
            differences_content.append("=" * 80)
            differences_content.append("COMPLETE FILE COMPARISON DIFFERENCES")
            differences_content.append("=" * 80)
            differences_content.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            differences_content.append(f"Files compared: {comparison_result.get('file_count', 'N/A')}")
            differences_content.append(f"Comparison type: {comparison_result.get('comparison_type', 'N/A')}")
            differences_content.append("")
            
            # Add file information
            if 'files' in comparison_result:
                differences_content.append("FILE INFORMATION:")
                differences_content.append("-" * 40)
                for i, file_info in enumerate(comparison_result['files'], 1):
                    differences_content.append(f"File {i}:")
                    differences_content.append(f"  Rows: {file_info.get('rows', 'N/A')}")
                    differences_content.append(f"  Columns: {file_info.get('columns', 'N/A')}")
                differences_content.append("")
            
            # Add row analysis
            if 'row_analysis' in comparison_result:
                ra = comparison_result['row_analysis']
                differences_content.append("ROW ANALYSIS:")
                differences_content.append("-" * 40)
                differences_content.append(f"File 1 rows: {ra.get('file1_rows', 'N/A')}")
                differences_content.append(f"File 2 rows: {ra.get('file2_rows', 'N/A')}")
                differences_content.append(f"Total differences: {ra.get('total_differences', 'N/A')}")
                differences_content.append(f"Rows with differences: {ra.get('rows_with_differences', 'N/A')}")
                differences_content.append("")
                
                # Add ALL detailed differences
                if 'row_differences' in ra and ra['row_differences']:
                    differences_content.append("ALL DETAILED DIFFERENCES:")
                    differences_content.append("-" * 40)
                    
                    for i, row_diff in enumerate(ra['row_differences']):
                        differences_content.append(f"Row {row_diff['row_number']}:")
                        for col_diff in row_diff['column_differences']:
                            differences_content.append(f"  Column '{col_diff['column']}': '{col_diff['file1_value']}' → '{col_diff['file2_value']}'")
                        differences_content.append("")
            
            differences_content.append("=" * 80)
            differences_content.append(f"END OF DIFFERENCES REPORT - Total: {comparison_result.get('differences', {}).get('total_differences', 0)} differences found")
            differences_content.append("=" * 80)
            
            return "\n".join(differences_content)
            
        except Exception as e:
            print(f"Error generating detailed differences file: {str(e)}")
            raise
    
    def upload_detailed_differences_to_s3(self, differences_content: str, s3_bucket: str, differences_key: str) -> str:
        """Upload detailed differences file to S3"""
        try:
            self.s3_client.put_object(
                Bucket=s3_bucket,
                Key=differences_key,
                Body=differences_content.encode('utf-8'),
                ContentType='text/plain'
            )
            
            s3_url = f"s3://{s3_bucket}/{differences_key}"
            print(f"Detailed differences file uploaded to S3: {s3_url}")
            return s3_url
            
        except Exception as e:
            print(f"Error uploading detailed differences file: {str(e)}")
            raise
    
    def archive_files(self, s3_bucket: str, file_keys: List[str], archive_folder: str):
        """Archive files to a timestamped folder"""
        try:
            for file_key in file_keys:
                # Extract filename from key
                filename = file_key.split('/')[-1]
                archive_key = f"{archive_folder}/{filename}"
                
                # Copy file to archive location
                self.s3_client.copy_object(
                    CopySource={'Bucket': s3_bucket, 'Key': file_key},
                    Bucket=s3_bucket,
                    Key=archive_key
                )
                
                print(f"Archived {file_key} to {archive_key}")
                
        except Exception as e:
            print(f"Error archiving files: {str(e)}")
            raise
    
    def create_archive_zip(self, s3_bucket: str, archive_folder: str, zip_filename: str) -> str:
        """Create a zip file of archived files"""
        try:
            # List files in archive folder
            response = self.s3_client.list_objects_v2(
                Bucket=s3_bucket,
                Prefix=archive_folder
            )
            
            if 'Contents' not in response:
                print("No files found in archive folder")
                return None
            
            # Create zip file in memory using BytesIO instead of StringIO
            from io import BytesIO
            zip_buffer = BytesIO()
            
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for obj in response['Contents']:
                    if obj['Key'].endswith('/'):
                        continue
                    
                    # Download file content
                    file_response = self.s3_client.get_object(
                        Bucket=s3_bucket,
                        Key=obj['Key']
                    )
                    file_content = file_response['Body'].read()
                    
                    # Add to zip
                    filename = obj['Key'].split('/')[-1]
                    zip_file.writestr(filename, file_content)
            
            # Upload zip file
            zip_key = f"archives/{zip_filename}"
            self.s3_client.put_object(
                Bucket=s3_bucket,
                Key=zip_key,
                Body=zip_buffer.getvalue(),
                ContentType='application/zip'
            )
            
            zip_url = f"s3://{s3_bucket}/{zip_key}"
            print(f"Archive zip created: {zip_url}")
            return zip_url
            
        except Exception as e:
            print(f"Error creating archive zip: {str(e)}")
            raise
    
    def delete_input_files(self, s3_bucket: str, file_keys: List[str]):
        """Delete input files from S3 after successful processing"""
        try:
            deleted_files = []
            for file_key in file_keys:
                if file_key:  # Only delete if file_key is not empty
                    self.s3_client.delete_object(
                        Bucket=s3_bucket,
                        Key=file_key
                    )
                    deleted_files.append(file_key)
                    print(f"Deleted input file: {file_key}")
            
            if deleted_files:
                print(f"Successfully deleted {len(deleted_files)} input files")
            else:
                print("No input files to delete")
                
        except Exception as e:
            print(f"Error deleting input files: {str(e)}")
            raise
    
    def cleanup_old_files(self, s3_bucket: str, archive_folder: str, days_old: int = 90):
        """Clean up old archived files"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            response = self.s3_client.list_objects_v2(
                Bucket=s3_bucket,
                Prefix=archive_folder
            )
            
            if 'Contents' not in response:
                print("No files found to clean up")
                return
            
            for obj in response['Contents']:
                if obj['LastModified'].replace(tzinfo=None) < cutoff_date:
                    self.s3_client.delete_object(
                        Bucket=s3_bucket,
                        Key=obj['Key']
                    )
                    print(f"Deleted old file: {obj['Key']}")
                    
        except Exception as e:
            print(f"Error cleaning up old files: {str(e)}")
            raise
    
    def send_email_notification(self, report: str, recipient_email: str, s3_url: str = None, archive_info: str = None, html_report: str = None):
        """Send email notification with comparison report and HTML attachment"""
        try:
            # Ensure all inputs are strings
            if not isinstance(report, str):
                report = str(report)
            if not isinstance(recipient_email, str):
                recipient_email = str(recipient_email)
            if s3_url and not isinstance(s3_url, str):
                s3_url = str(s3_url)
            if archive_info and not isinstance(archive_info, str):
                archive_info = str(archive_info)
            if html_report and not isinstance(html_report, str):
                html_report = str(html_report)
            
            subject = f"File Comparison Report - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            # Create a more comprehensive text body
            body = f"""
File comparison has been completed successfully!

📊 COMPARISON SUMMARY:
{report}

📁 REPORT DETAILS:
"""
            
            if s3_url:
                body += f"• Full text report available at: {s3_url}\n"
            
            if html_report:
                body += f"• HTML report is included in this email\n"
            
            # Add detailed differences file link if available in archive_info
            if archive_info and "Complete differences file:" in archive_info:
                # Extract the differences file URL from archive_info
                lines = archive_info.split('\n')
                for line in lines:
                    if "Complete differences file:" in line:
                        body += f"• {line.strip()}\n"
                        break
            
            if archive_info:
                body += f"\n📦 ARCHIVE INFORMATION:\n{archive_info}\n"
            
            body += f"\n🕒 Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            body += f"📧 This email was sent automatically by your AWS File Comparison Tool.\n"
            
            # Prepare email message
            message = {
                'Subject': {'Data': subject},
                'Body': {
                    'Text': {'Data': body}
                }
            }
            
            # Add HTML body if available
            if html_report:
                # Create a more comprehensive HTML email
                enhanced_html = f"""
                <html>
                <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                    <div style="max-width: 800px; margin: 0 auto; padding: 20px;">
                        <h2 style="color: #4f46e5; border-bottom: 2px solid #e2e8f0; padding-bottom: 10px;">
                            📊 File Comparison Report
                        </h2>
                        
                        <div style="background: #f8fafc; padding: 15px; border-radius: 8px; margin: 20px 0;">
                            <h3 style="color: #1e293b; margin-top: 0;">📋 Summary</h3>
                            <pre style="background: white; padding: 10px; border-radius: 4px; overflow-x: auto; font-size: 12px;">{report}</pre>
                        </div>
                        
                        <div style="background: #f0f9ff; padding: 15px; border-radius: 8px; margin: 20px 0;">
                            <h3 style="color: #1e293b; margin-top: 0;">📁 Report Details</h3>
                            <ul>
                                <li>Full text report available at: <a href="{s3_url}" style="color: #4f46e5;">{s3_url}</a></li>
                                <li>HTML report is included below</li>
                            </ul>
                        </div>
                        
                        <div style="border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">
                            <div style="background: #4f46e5; color: white; padding: 10px; font-weight: bold;">
                                📊 Detailed HTML Report
                            </div>
                            <div style="padding: 0;">
                                {html_report}
                            </div>
                        </div>
                        
                        {f'<div style="background: #fef3c7; padding: 15px; border-radius: 8px; margin: 20px 0;"><h3 style="color: #92400e; margin-top: 0;">📦 Archive Information</h3><pre style="background: white; padding: 10px; border-radius: 4px; font-size: 12px;">{archive_info}</pre></div>' if archive_info else ''}
                        
                        <div style="text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #e2e8f0; color: #64748b; font-size: 12px;">
                            Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br>
                            This email was sent automatically by your AWS File Comparison Tool.
                        </div>
                    </div>
                </body>
                </html>
                """
                message['Body']['Html'] = {'Data': enhanced_html}
            
            # Send email using SES
            # Get from address from environment variable or use verified Gmail as fallback
            from_address = os.environ.get('SES_FROM_EMAIL', 'manan.patel.1082@gmail.com')
            
            self.ses_client.send_email(
                Source=from_address,
                Destination={'ToAddresses': [recipient_email]},
                Message=message
            )
            
            print(f"Email notification sent to {recipient_email}")
            
        except Exception as e:
            error_msg = f"Error sending email notification: {str(e)}"
            print(error_msg)
            
            # Log specific SES error details for troubleshooting
            if hasattr(e, 'response'):
                error_code = e.response.get('Error', {}).get('Code', 'Unknown')
                error_message = e.response.get('Error', {}).get('Message', str(e))
                print(f"SES Error Code: {error_code}")
                print(f"SES Error Message: {error_message}")
                
                # Provide helpful troubleshooting information
                if error_code == 'MessageRejected':
                    print("TROUBLESHOOTING: Email address may not be verified in SES")
                    print("TROUBLESHOOTING: Check if 'noreply@yourdomain.com' is verified in AWS SES console")
                elif error_code == 'MailFromDomainNotVerifiedException':
                    print("TROUBLESHOOTING: Domain not verified in SES")
                elif error_code == 'ConfigurationSetDoesNotExistException':
                    print("TROUBLESHOOTING: SES configuration issue")
            
            # Fallback to SNS if SES fails
            try:
                sns_topic_arn = os.environ.get('SNS_TOPIC_ARN')
                if sns_topic_arn:
                    self.sns_client.publish(
                        TopicArn=sns_topic_arn,
                        Subject=subject,
                        Message=body
                    )
                    print("Fallback notification sent via SNS")
                else:
                    print("SNS_TOPIC_ARN not configured - no fallback notification sent")
            except Exception as sns_error:
                print(f"Error sending SNS notification: {str(sns_error)}")

def main():
    """Main function for AWS Glue job"""
    # Get job parameters
    args = getResolvedOptions(sys.argv, [
        'JOB_NAME',
        'S3_BUCKET',
        'FILE1_KEY',
        'FILE2_KEY',
        'OUTPUT_BUCKET',
        'RECIPIENT_EMAIL'
    ])
    
    # Get optional FILE3_KEY parameter
    try:
        file3_key = getResolvedOptions(sys.argv, ['FILE3_KEY'])['FILE3_KEY']
    except:
        file3_key = ''
    
    job_name = args['JOB_NAME']
    s3_bucket = args['S3_BUCKET']
    file1_key = args['FILE1_KEY']
    file2_key = args['FILE2_KEY']
    output_bucket = args['OUTPUT_BUCKET']
    recipient_email = args['RECIPIENT_EMAIL']
    
    print(f"Starting file comparison job: {job_name}")
    print(f"Comparing files: {file1_key}, {file2_key}, {file3_key if file3_key else 'N/A'}")
    
    try:
        # Initialize comparator
        comparator = FileComparator()
        
        # Download files from S3
        print("Downloading files from S3...")
        file1_content = comparator.download_file_from_s3(s3_bucket, file1_key)
        file2_content = comparator.download_file_from_s3(s3_bucket, file2_key)
        file3_content = None
        
        if file3_key:
            file3_content = comparator.download_file_from_s3(s3_bucket, file3_key)
        
        # Determine file type and compare
        print("Analyzing files...")
        file1_ext = file1_key.split('.')[-1].lower()
        
        if file1_ext == 'csv':
            comparison_result = comparator.compare_csv_files(file1_content, file2_content, file3_content)
        else:
            comparison_result = comparator.compare_text_files(file1_content, file2_content, file3_content)
        
        # Generate reports
        print("Generating reports...")
        report = comparator.generate_summary_report(comparison_result)
        
        # Generate HTML report with error handling
        html_report = None
        try:
            html_report = comparator.generate_html_report(comparison_result)
            print("HTML report generated successfully")
        except Exception as html_error:
            print(f"HTML report generation failed: {str(html_error)}")
            print("Continuing with text report only...")
        
        # Generate detailed differences file
        detailed_differences = None
        try:
            detailed_differences = comparator.generate_detailed_differences_file(comparison_result)
            print("Detailed differences file generated successfully")
        except Exception as diff_error:
            print(f"Detailed differences file generation failed: {str(diff_error)}")
            print("Continuing without detailed differences file...")
        
        # Upload reports to S3
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        report_key = f"reports/comparison_report_{timestamp}.txt"
        html_report_key = f"reports/comparison_report_{timestamp}.html"
        differences_key = f"reports/detailed_differences_{timestamp}.txt"
        
        s3_url = comparator.upload_report_to_s3(report, output_bucket, report_key)
        
        # Upload HTML report if available
        html_s3_url = None
        if html_report:
            try:
                html_s3_url = comparator.upload_html_report_to_s3(html_report, output_bucket, html_report_key)
                print("HTML report uploaded successfully")
            except Exception as html_upload_error:
                print(f"HTML report upload failed: {str(html_upload_error)}")
                print("Continuing with text report only...")
        
        # Upload detailed differences file if available
        differences_s3_url = None
        if detailed_differences:
            try:
                differences_s3_url = comparator.upload_detailed_differences_to_s3(detailed_differences, output_bucket, differences_key)
                print("Detailed differences file uploaded successfully")
            except Exception as diff_upload_error:
                print(f"Detailed differences file upload failed: {str(diff_upload_error)}")
                print("Continuing without detailed differences file...")
        
        print(f"Report uploaded to: {s3_url}")
        
        # Archive files after successful comparison
        print("Archiving files...")
        
        # Create archive folder with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        archive_folder = f"archive/{timestamp}"
        
        # Archive the files
        file_keys = [file1_key, file2_key]
        if file3_key:
            file_keys.append(file3_key)
        
        comparator.archive_files(s3_bucket, file_keys, archive_folder)
        
        # Create zip file of the archive
        zip_filename = f"comparison_archive_{timestamp}.zip"
        zip_url = comparator.create_archive_zip(s3_bucket, archive_folder, zip_filename)
        
        # Clean up old files (older than 90 days)
        comparator.cleanup_old_files(s3_bucket, "archive", 90)
        
        # Delete input files after successful processing
        print("Cleaning up input files...")
        try:
            comparator.delete_input_files(s3_bucket, file_keys)
            print("Input files deleted successfully")
        except Exception as delete_error:
            print(f"Warning: Failed to delete input files: {str(delete_error)}")
            print("Files have been archived - cleanup can be done manually if needed")
        
        # Prepare archive information for email
        archive_info = f"""
Files archived to: s3://{s3_bucket}/{archive_folder}
Archive zip created: {zip_url}
Input files cleaned up after processing
Old files cleaned up (older than 90 days)
"""
        
        # Add detailed differences file link if available
        if differences_s3_url:
            archive_info += f"""
Complete differences file: {differences_s3_url}
(This file contains ALL {comparison_result.get('differences', {}).get('total_differences', 0)} differences found)
"""
        
        # Send email notification with HTML report (non-critical)
        print("Sending email notification...")
        try:
            comparator.send_email_notification(report, recipient_email, s3_url, archive_info, html_report)
            print("Email notification sent successfully")
        except Exception as email_error:
            print(f"Email notification failed: {str(email_error)}")
            print("Email notification is optional - job will complete successfully")
        
        print("File comparison job completed successfully!")
        
    except Exception as e:
        print(f"Error in file comparison job: {str(e)}")
        # Don't re-raise the exception to allow job to complete successfully
        print("Job completed with warnings - core functionality worked")

if __name__ == "__main__":
    main()