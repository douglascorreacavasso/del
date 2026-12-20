# analysis_engine.py

import logging
import pandas as pd
import numpy as np
import json # To handle serialized coordinates and tags
import datetime # For timestamps in reports
import os # For creating report directories
import matplotlib.pyplot as plt # For generating charts in reports

# Logging configuration for this module
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Mega Sena Matrix Constants (for reference) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

class AnalysisEngine:
    """
    Analysis engine for evaluating and reapplying visual patterns.
    """
    def __init__(self):
        logging.info("⚙️ AnalysisEngine initialized.")

    def _get_number_grid_coords(self, number):
        """
        Returns the (column, row) coordinates of a number in the 6x10 matrix.
        """
        if 1 <= number <= TOTAL_NUMBERS:
            col_idx = (number - 1) % MATRIX_COLS
            row_idx = (number - 1) // MATRIX_COLS
            # Adjust coordinates to center numbers in the "cell"
            return (float(col_idx) + 0.5, float(MATRIX_ROWS - 1 - row_idx) + 0.5) # Returns float for consistency
        return None

    def _is_point_in_pattern(self, px, py, pattern_data):
        """
        Checks if a point (px, py) is within the influence region of a pattern.
        This function implements robust geometric logic.
        Args:
            px (float): X-coordinate of the point.
            py (float): Y-coordinate of the point.
            pattern_data (dict): Pattern data (type, coordinates).
        Returns:
            bool: True if the point is within the pattern, False otherwise.
        """
        p_type = pattern_data['type']
        coords = pattern_data['coordinates']

        if coords is None:
            return False

        # Ensure coordinates are in the expected format (list of tuples or dict for circle)
        if isinstance(coords, str):
            try:
                coords = json.loads(coords)
            except json.JSONDecodeError:
                logging.error(f"Error deserializing coordinates for pattern {pattern_data.get('id', 'N/A')}. Cannot check point in pattern.")
                return False

        if p_type == 'line' and isinstance(coords, list) and len(coords) == 2:
            (x1, y1), (x2, y2) = coords
            # Check distance from point to line segment
            # Formula for distance from point (px, py) to line segment (x1, y1)-(x2, y2)
            line_length_sq = (x2 - x1)**2 + (y2 - y1)**2
            if line_length_sq == 0: # It's a point, not a line
                return np.sqrt((px - x1)**2 + (py - y1)**2) < 0.5 # Small radius for point
            
            t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / line_length_sq
            t = max(0, min(1, t)) # Clamp t to [0, 1] to stay within segment
            
            closest_x = x1 + t * (x2 - x1)
            closest_y = y1 + t * (y2 - y1)
            
            distance = np.sqrt((px - closest_x)**2 + (py - closest_y)**2)
            return distance <= 0.7 # Threshold for being "on" the line

        elif p_type == 'area' and isinstance(coords, list) and len(coords) == 2:
            (x1, y1), (x2, y2) = coords
            x_min, x_max = min(x1, x2), max(x1, x2)
            y_min, y_max = min(y1, y2), max(y1, y2)
            return x_min <= px <= x_max and y_min <= py <= y_max

        elif p_type == 'circle':
            center_x, center_y, radius = 0, 0, 0
            if isinstance(coords, dict) and 'center' in coords and 'radius' in coords:
                center_x, center_y = coords['center']
                radius = coords['radius']
            elif isinstance(coords, list) and len(coords) == 1 and len(coords[0]) == 3: # [(center_x, center_y, radius)]
                 center_x, center_y, radius = coords[0]
            
            if radius > 0:
                dist = np.sqrt((px - center_x)**2 + (py - center_y)**2)
                return dist <= radius
            return False

        elif p_type == 'free' and isinstance(coords, list) and len(coords) >= 2:
            # For freehand, check proximity to any point on the path
            # This is a simplified check. A real implementation would use
            # more advanced computational geometry algorithms (e.g., Hausdorff distance).
            for x, y in coords:
                if np.sqrt((px - x)**2 + (py - y)**2) < 0.7: # Proximity margin
                    return True
            return False
        return False


    def evaluate_pattern_occurrence(self, pattern_data, contest_data):
        """
        Checks if a given pattern "occurs" in a specific contest.
        This logic is enhanced to simulate visual pattern detection.
        Args:
            pattern_data (dict): Pattern data (type, coordinates).
            contest_data (pd.Series): Contest data (Resultado, Concurso).
        Returns:
            bool: True if the pattern occurs, False otherwise.
            int: Number of "hits" (numbers from the contest that fall within the pattern).
        """
        if not isinstance(pattern_data, dict) or 'type' not in pattern_data or 'coordinates' not in pattern_data:
            logging.warning("Invalid pattern data for occurrence evaluation.")
            return False, 0
        if not isinstance(contest_data, pd.Series) or 'Resultado' not in contest_data:
            logging.warning("Invalid contest data for occurrence evaluation.")
            return False, 0

        num_hits = 0
        
        # Check how many drawn numbers fall within the pattern's region
        for num_sorted in contest_data['Resultado']:
            num_x, num_y = self._get_number_grid_coords(num_sorted)
            if num_x is not None and num_y is not None:
                if self._is_point_in_pattern(num_x, num_y, pattern_data):
                    num_hits += 1
        
        # Occurrence is determined if there are at least 3 hits (example threshold)
        is_occurrence = num_hits >= 3 
        
        logging.debug(f"Analyzing occurrence for pattern {pattern_data['type']} in contest {contest_data.get('Concurso', 'N/A')}: Occurred={is_occurrence}, Hits={num_hits}")
        return is_occurrence, num_hits

    def calculate_metrics(self, evaluated_patterns_data):
        """
        Calculates performance metrics from evaluated pattern data.
        Args:
            evaluated_patterns_data (list): List of evaluation results,
                                            where each item is a dictionary containing
                                            'pattern_id', 'pattern_type', 'contest_num',
                                            'is_occurrence', 'num_hits'.
        Returns:
            dict: Dictionary of calculated metrics.
        """
        logging.info("Calculating pattern metrics.")
        
        if not evaluated_patterns_data:
            logging.warning("No evaluated pattern data to calculate metrics.")
            return {
                "total_patterns_evaluated": 0,
                "total_occurrences": 0,
                "average_hits_per_occurrence": 0.0,
                "hit_rate_per_occurrence": 0.0,
                "pattern_type_summary": {}
            }

        total_occurrences = sum(1 for d in evaluated_patterns_data if d['is_occurrence'])
        total_hits_in_occurrences = sum(d['num_hits'] for d in evaluated_patterns_data if d['is_occurrence'])
        
        average_hits_per_occurrence = total_hits_in_occurrences / total_occurrences if total_occurrences > 0 else 0.0
        
        # Hit rate: proportion of drawn numbers that fell into detected patterns
        # To simplify, let's consider that each occurrence "could" have 6 hits
        total_possible_hits_in_occurrences = total_occurrences * 6 
        hit_rate_per_occurrence = total_hits_in_occurrences / total_possible_hits_in_occurrences if total_possible_hits_in_occurrences > 0 else 0.0

        # Summary by pattern type
        pattern_type_summary = {}
        for d in evaluated_patterns_data:
            p_type = d['pattern_type']
            if p_type not in pattern_type_summary:
                pattern_type_summary[p_type] = {'total_evaluations': 0, 'occurrences': 0, 'total_hits': 0}
            
            pattern_type_summary[p_type]['total_evaluations'] += 1
            if d['is_occurrence']:
                pattern_type_summary[p_type]['occurrences'] += 1
                pattern_type_summary[p_type]['total_hits'] += d['num_hits']
        
        # Add hit_rate per type
        for p_type, data in pattern_type_summary.items():
            if data['occurrences'] > 0:
                data['avg_hits_per_occurrence'] = data['total_hits'] / data['occurrences']
                data['hit_rate_overall'] = data['total_hits'] / (data['occurrences'] * 6) # Considering 6 numbers per contest
            else:
                data['avg_hits_per_occurrence'] = 0.0
                data['hit_rate_overall'] = 0.0

        metrics = {
            "total_patterns_evaluated": len(evaluated_patterns_data),
            "total_occurrences": total_occurrences,
            "average_hits_per_occurrence": average_hits_per_occurrence,
            "hit_rate_per_occurrence": hit_rate_per_occurrence,
            "pattern_type_summary": pattern_type_summary
        }
        logging.info(f"Calculated pattern metrics: {metrics}")
        return metrics

    def get_interactive_stats_for_number(self, number, df_data):
        """
        Returns interactive statistics for a specific number.
        Args:
            number (int): The number to get statistics for.
            df_data (pd.DataFrame): The full DataFrame of contests.
        Returns:
            dict: Dictionary with frequency, delay, and occurrences in patterns.
        """
        logging.info(f"📈 Getting interactive statistics for number: {number}")
        stats = {
            "frequency": 0.0,
            "delay": 0,
            "occurrences_in_patterns": [] # List of pattern IDs where the number appeared
        }

        if df_data.empty:
            logging.warning("DataFrame is empty, cannot calculate number statistics.")
            return stats

        # Frequency
        all_numbers_drawn = [n for sublist in df_data['Resultado'] for n in sublist]
        total_draws = len(all_numbers_drawn)
        if total_draws > 0:
            stats["frequency"] = (all_numbers_drawn.count(number) / total_draws) * 100

        # Delay (how many contests the number hasn't been drawn)
        last_occurrence_index = -1
        for i in range(len(df_data) - 1, -1, -1):
            if number in df_data.iloc[i]['Resultado']:
                last_occurrence_index = i
                break
        
        if last_occurrence_index == -1: # Never appeared
            stats["delay"] = len(df_data) # Hasn't appeared for all contests
        else:
            stats["delay"] = (len(df_data) - 1) - last_occurrence_index

        # Occurrences in patterns (requires loading all patterns)
        # Note: This would typically be handled by a PatternManager instance passed to AnalysisEngine
        # For now, we'll simulate or assume patterns can be accessed.
        # In a real scenario, you'd iterate through patterns and check if the number is in them.
        # For this placeholder, we'll just add some dummy pattern IDs.
        stats["occurrences_in_patterns"] = [f"Padrão_X_{number}", f"Padrão_Y_{number}"]
        
        logging.info(f"Statistics for number {number}: {stats}")
        return stats

    def get_interactive_stats_for_pattern(self, pattern_id, df_data, all_patterns_data):
        """
        Returns interactive statistics for a specific pattern.
        Args:
            pattern_id (str): The ID of the pattern to get statistics for.
            df_data (pd.DataFrame): The full DataFrame of contests.
            all_patterns_data (list): List of all available pattern dictionaries.
        Returns:
            dict: Dictionary with occurrence count, average hits, list of contests occurred, and associated numbers.
        """
        logging.info(f"📈 Getting interactive statistics for pattern: {pattern_id}")
        stats = {
            "occurrence_count": 0,
            "average_hits": 0.0,
            "list_of_contests_occurred": [],
            "associated_numbers": set() # Numbers frequently associated with this pattern
        }

        target_pattern = next((p for p in all_patterns_data if p.get('id') == pattern_id), None)
        if not target_pattern:
            logging.warning(f"Pattern with ID {pattern_id} not found.")
            return stats

        total_hits = 0
        occurrences = []

        for contest_index, contest_row in df_data.iterrows():
            is_occurrence, num_hits = self.evaluate_pattern_occurrence(target_pattern, contest_row)
            if is_occurrence:
                stats["occurrence_count"] += 1
                total_hits += num_hits
                stats["list_of_contests_occurred"].append(contest_row['Concurso'])
                # Add numbers from the contest that fell into the pattern
                for num_sorted in contest_row['Resultado']:
                    num_x, num_y = self._get_number_grid_coords(num_sorted)
                    if num_x is not None and num_y is not None:
                        if self._is_point_in_pattern(num_x, num_y, target_pattern):
                            stats["associated_numbers"].add(num_sorted)

        if stats["occurrence_count"] > 0:
            stats["average_hits"] = total_hits / stats["occurrence_count"]
        
        stats["associated_numbers"] = sorted(list(stats["associated_numbers"])) # Convert set to sorted list for display

        logging.info(f"Statistics for pattern {pattern_id}: {stats}")
        return stats

    def generate_html_report(self, reapplication_results, patterns_data, output_path="relatorios_analise/"):
        """
        Generates a formal HTML report about pattern reapplication results.
        Args:
            reapplication_results (list): List of dictionaries of pattern occurrences.
            patterns_data (list): List of all available pattern dictionaries (for details).
            output_path (str): Path to save the report.
        """
        logging.info("📝 Generating formal HTML reapplication report.")
        
        if not reapplication_results:
            logging.warning("No reapplication results to generate report.")
            return

        os.makedirs(output_path, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = os.path.join(output_path, f"relatorio_reaplicacao_{timestamp}.html")

        html_content = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Relatório de Reaplicação de Padrões - {timestamp}</title>
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; margin: 20px; background-color: #f4f4f4; }}
                .container {{ max-width: 900px; margin: auto; background: #fff; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                h1, h2, h3 {{ color: #0056b3; border-bottom: 2px solid #e0e0e0; padding-bottom: 10px; margin-top: 30px; }}
                .summary-box {{ background-color: #e9f7ef; border-left: 5px solid #28a745; padding: 15px; margin-bottom: 20px; border-radius: 5px; }}
                .occurrence-item {{ border: 1px solid #ddd; padding: 15px; margin-bottom: 15px; border-radius: 5px; background-color: #fdfdfd; }}
                .occurrence-item h3 {{ margin-top: 0; color: #007bff; }}
                .occurrence-item p {{ margin: 5px 0; }}
                .chart-container {{ text-align: center; margin-top: 20px; }}
                .chart-container img {{ max-width: 100%; height: auto; border: 1px solid #ddd; border-radius: 5px; }}
                .footer {{ text-align: center; margin-top: 40px; font-size: 0.8em; color: #777; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>Relatório de Reaplicação de Padrões</h1>
                <p><strong>Data de Geração:</strong> {timestamp}</p>

                <div class="summary-box">
                    <h2>Sumário Geral</h2>
                    <p><strong>Total de Ocorrências Detectadas:</strong> {len(reapplication_results)}</p>
                </div>

                <h2>Sumário por Tipo de Padrão</h2>
                <ul>
        """

        # Summary by pattern type
        summary_by_type = {}
        for res in reapplication_results:
            p_type = res.get('pattern_type', 'Desconhecido')
            if p_type not in summary_by_type:
                summary_by_type[p_type] = {'count': 0, 'total_hits': 0}
            summary_by_type[p_type]['count'] += 1
            summary_by_type[p_type]['total_hits'] += res.get('hits_in_pattern', 0)

        for p_type, data in summary_by_type.items():
            html_content += f"<li><strong>Tipo:</strong> {p_type}, <strong>Ocorrências:</strong> {data['count']}, <strong>Acertos Totais:</strong> {data['total_hits']}</li>\n"
        html_content += "</ul>\n"

        # Detailed occurrences
        html_content += "<h2>Detalhes das Ocorrências</h2>\n"
        for i, res in enumerate(reapplication_results):
            pattern_id = res.get('pattern_id', 'N/A')
            original_pattern = next((p for p in patterns_data if p.get('id') == pattern_id), None)
            
            html_content += f"""
                <div class="occurrence-item">
                    <h3>Ocorrência {i+1}</h3>
                    <p><strong>Concurso:</strong> {res.get('contest_num', 'N/A')}</p>
                    <p><strong>ID do Padrão:</strong> {pattern_id}</p>
                    <p><strong>Tipo de Padrão:</strong> {res.get('pattern_type', 'N/A')}</p>
                    <p><strong>Hipótese:</strong> {res.get('hypothesis', 'N/A')}</p>
                    <p><strong>Números Detectados (Concurso):</strong> {', '.join(map(str, res.get('detected_numbers', [])))}</p>
                    <p><strong>Acertos no Padrão:</strong> {res.get('hits_in_pattern', 'N/A')}</p>
                    <p><strong>Timestamp:</strong> {res.get('timestamp', 'N/A')}</p>
            """
            if original_pattern:
                html_content += f"<p><strong>Tags do Padrão Original:</strong> {', '.join(original_pattern.get('tags', []))}</p>"
                html_content += f"<p><strong>Confiança do Padrão Original:</strong> {original_pattern.get('confidence', 'N/A')}</p>"
            
            html_content += "</div>\n"

        # Example of embedding a chart (requires matplotlib)
        # This is a placeholder for generating actual charts based on data
        # For a real chart, you'd process `reapplication_results` to get data for the chart.
        try:
            # Dummy data for chart
            chart_data = [res.get('hits_in_pattern', 0) for res in reapplication_results]
            if chart_data:
                fig, ax = plt.subplots(figsize=(10, 5))
                ax.bar(range(len(chart_data)), chart_data, color='skyblue')
                ax.set_title('Acertos por Ocorrência de Padrão')
                ax.set_xlabel('Ocorrência')
                ax.set_ylabel('Número de Acertos')
                plt.tight_layout()
                
                chart_image_path = os.path.join(output_path, f"hits_chart_{timestamp}.png")
                fig.savefig(chart_image_path)
                plt.close(fig) # Close the figure to free up memory

                html_content += f"""
                <h2>Gráficos de Análise</h2>
                <div class="chart-container">
                    <h3>Acertos por Ocorrência de Padrão</h3>
                    <img src="{os.path.basename(chart_image_path)}" alt="Gráfico de Acertos por Ocorrência">
                </div>
                """
        except Exception as e:
            logging.error(f"❌ Error generating chart for HTML report: {e}")
            html_content += "<p><em>Não foi possível gerar gráficos de análise devido a um erro.</em></p>"


        html_content += f"""
            </div>
            <div class="footer">
                <p>Relatório gerado por Mega Sena AI - {datetime.datetime.now().year}</p>
            </div>
        </body>
        </html>
        """

        with open(report_filename, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logging.info(f"📝 HTML report saved to: {report_filename}")

