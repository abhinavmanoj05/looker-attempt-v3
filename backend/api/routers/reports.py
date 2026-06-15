"""
Report generation API endpoints
"""
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.security import get_current_user
from backend.models.case import Case, OSINTJob, EvidenceFile
from backend.services.report_generator import ReportGenerator

router = APIRouter()
report_gen = ReportGenerator()

@router.get("/{case_id}")
async def generate_report(
    case_id: UUID,
    format: str = Query("html", regex="^(html|json)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Generate an investigation report for a case"""
    # 1. Fetch case data
    result = await db.execute(select(Case).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    
    # 2. Fetch OSINT results
    result = await db.execute(select(OSINTJob).where(OSINTJob.case_id == case_id))
    jobs = result.scalars().all()
    
    osint_results = []
    for job in jobs:
        if job.result_data:
            # Map job data to template expected structure
            osint_results.append({
                "target_value": job.target_value,
                "target_type": job.job_type,
                "findings": job.result_data.get("findings", []),
                "digital_footprint": job.result_data.get("findings", []), # Template uses this for the table
                "risk_score": job.result_data.get("risk_score", 0),
                "summary": job.result_data.get("summary", "")
            })
    
    # 3. Fetch Network data (mock for now or fetch from neo4j if available)
    # For now, let's just provide an empty network summary or mock it
    network_data = {"nodes": [], "edges": []}
    
    try:
        from backend.core.database import neo4j_conn
        # This is a simplification; in a real app we'd fetch actual case nodes
        network_data = {"nodes": [{"id": 1, "label": case.case_number, "group": "case"}], "edges": []}
    except:
        pass

    # 4. Generate report
    try:
        case_dict = {
            "case_number": case.case_number,
            "title": case.title,
            "description": case.description,
            "crime_type": case.crime_type,
            "status": case.status,
            "priority": case.priority,
            "assigned_officer": case.assigned_officer,
            "created_at": case.created_at.isoformat() if case.created_at else None
        }
        
        report_content = report_gen.generate_investigation_report(
            case_data=case_dict,
            osint_results=osint_results,
            network_data=network_data,
            output_format=format
        )
        
        if format == "html":
            return HTMLResponse(content=report_content)
        else:
            import json
            return JSONResponse(content=json.loads(report_content))
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}")
