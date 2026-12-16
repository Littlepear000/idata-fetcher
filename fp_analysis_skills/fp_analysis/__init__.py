"""FP analysis skills: retrieval shortcuts and tested analyses for the economic-data web app.

Public entry points:
    tools.RESEARCH_TOOLS, tools.research_tool_result, tools.RESEARCH_PROMPT_ADDENDUM
    tools.ANALYSIS_TOOLS, tools.analysis_tool_result, tools.configure
    agent.run_analysis_agent
    registry.catalog, registry.check_requirements
    chart_updates.run_chart_update (regular-update charts: global_debt_trend, main_fiscal_indicator_trend)
    panel.to_annual_panel, fiscal.r_minus_g, fiscal.dspb, aggregate.group_statistics, bloomberg.fetch_series
"""

__version__ = "0.2.0"
