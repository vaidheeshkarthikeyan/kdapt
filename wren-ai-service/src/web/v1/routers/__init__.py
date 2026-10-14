from fastapi import APIRouter

from src.web.v1.routers import (
    ask,
    ask_feedbacks,
    chart,
    chart_adjustment,
    drill_down_adjustment,
    forecast,
    full_report,
    instructions,
    new_chart,
    new_chart_adjustment,
    pivot_suggestion,
    question_recommendation,
    relationship_recommendation,
    semantics_description,
    semantics_preparation,
    sql_answers,
    sql_corrections,
    sql_expression,
    sql_pairs,
    sql_question,
)

router = APIRouter()
router.include_router(ask.router)
router.include_router(ask_feedbacks.router)
router.include_router(question_recommendation.router)
router.include_router(relationship_recommendation.router)
router.include_router(semantics_description.router)
router.include_router(semantics_preparation.router)
router.include_router(sql_answers.router)
router.include_router(chart.router)
router.include_router(chart_adjustment.router)
router.include_router(new_chart.router)
router.include_router(new_chart_adjustment.router)
router.include_router(pivot_suggestion.router)
router.include_router(drill_down_adjustment.router)
router.include_router(forecast.router)
router.include_router(full_report.router)
router.include_router(sql_pairs.router)
router.include_router(sql_question.router)
router.include_router(instructions.router)
router.include_router(sql_corrections.router)
router.include_router(sql_expression.router)
