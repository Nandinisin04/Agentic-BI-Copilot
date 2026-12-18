"""50-question benchmark for the Agentic BI Copilot, run against the
fixed-seed dataset in seed_data.py (benchmark_customers + benchmark_orders).

expected_key_values are ground-truth numbers computed directly from the seed
data with pandas (see seed_data.get_merged_dataframe), not hand-calculated -
run_benchmark.py checks the system's actual numeric output against these
within a tolerance, the same 1% used by the ValidationAgent.
"""

BENCHMARK_QUESTIONS = [
    # --- Simple aggregation (10) --------------------------------------
    {
        "question": "What is the total revenue?",
        "category": "aggregation",
        "expected_sql_pattern": r"SUM\(.*revenue.*\)",
        "expected_key_values": {"total_revenue": 116925.27},
    },
    {
        "question": "How many total orders are there?",
        "category": "aggregation",
        "expected_sql_pattern": r"COUNT\(",
        "expected_key_values": {"order_count": 300},
    },
    {
        "question": "How many distinct customers have placed orders?",
        "category": "aggregation",
        "expected_sql_pattern": r"COUNT\(DISTINCT",
        "expected_key_values": {"customer_count": 93},
    },
    {
        "question": "What is the average order value?",
        "category": "aggregation",
        "expected_sql_pattern": r"AVG\(",
        "expected_key_values": {"avg_order_value": 389.75},
    },
    {
        "question": "What is the maximum single order revenue?",
        "category": "aggregation",
        "expected_sql_pattern": r"MAX\(",
        "expected_key_values": {"max_revenue": 2266.91},
    },
    {
        "question": "What is the minimum single order revenue?",
        "category": "aggregation",
        "expected_sql_pattern": r"MIN\(",
        "expected_key_values": {"min_revenue": 6.96},
    },
    {
        "question": "How many orders had revenue greater than 1000?",
        "category": "aggregation",
        "expected_sql_pattern": r"revenue\s*>\s*1000",
        "expected_key_values": {"count": 30},
    },
    {
        "question": "What is the total revenue for the Mid-Market segment?",
        "category": "aggregation",
        "expected_sql_pattern": r"segment\s*=\s*'Mid-Market'",
        "expected_key_values": {"total_revenue": 18923.08},
    },
    {
        "question": "What is the average order value for Mid-Market customers?",
        "category": "aggregation",
        "expected_sql_pattern": r"AVG\(.*revenue.*\).*Mid-Market",
        "expected_key_values": {"avg_order_value": 788.46},
    },
    {
        "question": "How many orders came from the Consumer segment?",
        "category": "aggregation",
        "expected_sql_pattern": r"segment\s*=\s*'Consumer'",
        "expected_key_values": {"count": 79},
    },
    # --- Filtering (10) -------------------------------------------------
    {
        "question": "What is the total revenue for the Enterprise segment only?",
        "category": "filtering",
        "expected_sql_pattern": r"segment\s*=\s*'Enterprise'",
        "expected_key_values": {"total_revenue": 71285.96},
    },
    {
        "question": "How many orders belong to the Enterprise segment?",
        "category": "filtering",
        "expected_sql_pattern": r"segment\s*=\s*'Enterprise'",
        "expected_key_values": {"count": 95},
    },
    {
        "question": "What is the total revenue for the SMB segment?",
        "category": "filtering",
        "expected_sql_pattern": r"segment\s*=\s*'SMB'",
        "expected_key_values": {"total_revenue": 13918.97},
    },
    {
        "question": "What is the total revenue for orders in the West region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'West'",
        "expected_key_values": {"total_revenue": 26097.42},
    },
    {
        "question": "What is the total revenue for orders in the North region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'North'",
        "expected_key_values": {"total_revenue": 33073.53},
    },
    {
        "question": "What is the total revenue for orders in the East region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'East'",
        "expected_key_values": {"total_revenue": 28635.47},
    },
    {
        "question": "How many orders were placed in the North region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'North'",
        "expected_key_values": {"count": 80},
    },
    {
        "question": "How many orders were placed in the West region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'West'",
        "expected_key_values": {"count": 64},
    },
    {
        "question": "What is the total revenue for orders in the South region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'South'",
        "expected_key_values": {"total_revenue": 29118.85},
    },
    {
        "question": "How many orders were placed in the South region?",
        "category": "filtering",
        "expected_sql_pattern": r"region\s*=\s*'South'",
        "expected_key_values": {"count": 82},
    },
    # --- Joins (5) --------------------------------------------------------
    {
        "question": "What is the total revenue by customer segment?",
        "category": "joins",
        "expected_sql_pattern": r"JOIN",
        "expected_key_values": {
            "Enterprise": 71285.96,
            "Mid-Market": 18923.08,
            "SMB": 13918.97,
            "Consumer": 12797.26,
        },
    },
    {
        "question": "Which customer segment generates the most revenue?",
        "category": "joins",
        "expected_sql_pattern": r"JOIN",
        "expected_key_values": {"top_segment": "Enterprise", "top_segment_revenue": 71285.96},
    },
    {
        "question": "What is the total revenue from Enterprise customers in the East region?",
        "category": "joins",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'.*region\s*=\s*'East'",
        "expected_key_values": {"total_revenue": 20789.32},
    },
    {
        "question": "What is the total revenue from SMB customers broken down by region?",
        "category": "joins",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'SMB'",
        "expected_key_values": {
            "North": 4573.55,
            "East": 4278.90,
            "West": 2754.76,
            "South": 2311.76,
        },
    },
    {
        "question": "What is the total revenue from Enterprise customers broken down by region?",
        "category": "joins",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'",
        "expected_key_values": {
            "East": 20789.32,
            "South": 19757.11,
            "North": 18224.12,
            "West": 12515.41,
        },
    },
    # --- Time analysis (10) -----------------------------------------------
    {
        "question": "What is the monthly revenue trend?",
        "category": "time_analysis",
        "expected_sql_pattern": r"DATE_TRUNC\('month'|EXTRACT\(MONTH",
        "expected_key_values": {"jan_2025": 5074.54, "dec_2025": 14014.30},
    },
    {
        "question": "What was the revenue in January 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"2025-01",
        "expected_key_values": {"total_revenue": 5074.54},
    },
    {
        "question": "What was the revenue in December 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"2025-12",
        "expected_key_values": {"total_revenue": 14014.30},
    },
    {
        "question": "What is the total revenue for Q2 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"quarter|Q2|04-01|06-30",
        "expected_key_values": {"total_revenue": 33830.72},
    },
    {
        "question": "What is the total revenue for Q3 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"quarter|Q3|07-01|09-30",
        "expected_key_values": {"total_revenue": 26781.39},
    },
    {
        "question": "How did revenue change from Q2 to Q3 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"quarter",
        "expected_key_values": {"q2_revenue": 33830.72, "q3_revenue": 26781.39},
    },
    {
        "question": "What is the total revenue for Q1 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"quarter|Q1|01-01|03-31",
        "expected_key_values": {"total_revenue": 28315.30},
    },
    {
        "question": "What is the total revenue for Q4 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"quarter|Q4|10-01|12-31",
        "expected_key_values": {"total_revenue": 27997.86},
    },
    {
        "question": "What is the total revenue from North region customers in Q1 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"region\s*=\s*'North'.*(quarter|01-01|03-31)",
        "expected_key_values": {"total_revenue": 11972.16},
    },
    {
        "question": "What was the revenue in February 2025?",
        "category": "time_analysis",
        "expected_sql_pattern": r"2025-02",
        "expected_key_values": {"total_revenue": 13682.93},
    },
    # --- Group comparison (5) -----------------------------------------
    {
        "question": "Which region performed best by total revenue?",
        "category": "group_comparison",
        "expected_sql_pattern": r"GROUP BY.*region.*ORDER BY",
        "expected_key_values": {"top_region": "North", "top_region_revenue": 33073.53},
    },
    {
        "question": "Compare total revenue across all regions.",
        "category": "group_comparison",
        "expected_sql_pattern": r"GROUP BY.*region",
        "expected_key_values": {
            "North": 33073.53,
            "South": 29118.85,
            "East": 28635.47,
            "West": 26097.42,
        },
    },
    {
        "question": "Compare order counts across all customer segments.",
        "category": "group_comparison",
        "expected_sql_pattern": r"GROUP BY.*segment",
        "expected_key_values": {"Consumer": 79, "Enterprise": 95, "Mid-Market": 24, "SMB": 102},
    },
    {
        "question": "Which customer segment has the highest average order value?",
        "category": "group_comparison",
        "expected_sql_pattern": r"GROUP BY.*segment.*AVG",
        "expected_key_values": {"top_segment": "Mid-Market", "top_segment_avg": 788.46},
    },
    {
        "question": "Which region has the fewest orders?",
        "category": "group_comparison",
        "expected_sql_pattern": r"GROUP BY.*region.*COUNT",
        "expected_key_values": {"lowest_region": "West", "lowest_region_count": 64},
    },
    # --- Complex / multi-condition (10) --------------------------------
    {
        "question": "What is the total revenue and order count for the Enterprise segment in the East region?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'.*region\s*=\s*'East'",
        "expected_key_values": {"total_revenue": 20789.32},
    },
    {
        "question": "Which segment and region combination generated the most revenue?",
        "category": "complex",
        "expected_sql_pattern": r"GROUP BY.*segment.*region|GROUP BY.*region.*segment",
        "expected_key_values": {"top_combo_revenue": 20789.32},
    },
    {
        "question": "What percentage of total revenue comes from the Enterprise segment?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN",
        "expected_key_values": {"enterprise_pct_of_total": 60.97},
    },
    {
        "question": "How does Q2 2025 Enterprise segment revenue compare to Q3 2025?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'.*quarter",
        "expected_key_values": {},
    },
    {
        "question": "What is the total revenue for orders over 1000 in the Enterprise segment?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*revenue\s*>\s*1000.*segment\s*=\s*'Enterprise'",
        "expected_key_values": {},
    },
    {
        "question": "List the top 5 highest-revenue orders with their segment and region.",
        "category": "complex",
        "expected_sql_pattern": r"ORDER BY.*revenue.*DESC.*LIMIT 5",
        "expected_key_values": {"top_order_revenue": 2266.91},
    },
    {
        "question": "What is the average order value by segment for orders in the North region?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*region\s*=\s*'North'.*GROUP BY.*segment",
        "expected_key_values": {},
    },
    {
        "question": "How many Enterprise customers placed at least one order over 1000?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'.*revenue\s*>\s*1000",
        "expected_key_values": {},
    },
    {
        "question": "What is the month-over-month revenue trend for the Enterprise segment?",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*segment\s*=\s*'Enterprise'.*(DATE_TRUNC|EXTRACT)",
        "expected_key_values": {},
    },
    {
        "question": "Rank customer segments by total revenue and show each one's share of the total.",
        "category": "complex",
        "expected_sql_pattern": r"JOIN.*GROUP BY.*segment",
        "expected_key_values": {
            "Enterprise": 71285.96,
            "Mid-Market": 18923.08,
            "SMB": 13918.97,
            "Consumer": 12797.26,
        },
    },
]

assert len(BENCHMARK_QUESTIONS) == 50, f"expected 50 questions, got {len(BENCHMARK_QUESTIONS)}"
