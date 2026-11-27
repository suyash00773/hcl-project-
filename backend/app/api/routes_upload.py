"""Upload, demo loading, and pipeline processing routes."""

from __future__ import annotations

import io
import logging

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas.fraud import ProcessPipelineRequest, UploadResponse
from app.services.data_cleaning import DataValidationError
from app.services.pipeline import pipeline_state

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Ingestion & Pipeline"])


@router.post("/upload", response_model=UploadResponse)
async def upload_csv(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported for transaction ingestion.")

    try:
        raw_bytes = await file.read()
        if not raw_bytes:
            raise DataValidationError("Uploaded file is empty (0 bytes).")
        raw_df = pd.read_csv(io.BytesIO(raw_bytes))
    except DataValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.warning("CSV parse error for %s: %s", file.filename, exc)
        raise HTTPException(
            status_code=400,
            detail="Unable to parse CSV file. Verify UTF-8 encoding and valid comma-separated formatting.",
        ) from exc

    preview_rows = raw_df.head(5).fillna("").to_dict(orient="records")
    try:
        summary, quality = pipeline_state.run_pipeline(
            raw_df=raw_df,
            dataset_name=file.filename,
            persist_exports=True,
        )
    except DataValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected pipeline failure during CSV upload")
        raise HTTPException(status_code=500, detail="Internal processing error while analyzing dataset.") from exc

    return UploadResponse(
        filename=file.filename,
        rows_detected=int(len(raw_df)),
        columns_detected=int(len(raw_df.columns)),
        preview_rows=preview_rows,
        schema_valid=True,
        validation_messages=quality.cleaning_operations,
        summary=summary,
        data_quality=quality,
    )


@router.post("/process")
def process_pipeline(request: ProcessPipelineRequest) -> dict:
    try:
        if request.source == "uploaded" and pipeline_state.raw_df is not None:
            summary, quality = pipeline_state.run_pipeline(
                raw_df=pipeline_state.raw_df,
                dataset_name=pipeline_state.dataset_name or "uploaded_dataset.csv",
                params=request,
                persist_exports=True,
            )
        else:
            summary, quality = pipeline_state.load_demo_dataset(params=request)
    except DataValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during pipeline reprocessing")
        raise HTTPException(status_code=500, detail="Failed to run fraud processing pipeline.") from exc

    return {"summary": summary, "data_quality": quality}
