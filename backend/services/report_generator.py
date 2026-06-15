"""
Generate investigation reports
"""
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path

import jinja2


class ReportGenerator:
    """
    Generate PDF and HTML reports
    """
    
    def __init__(self):
        self.template_dir = Path(__file__).parent / "templates"
        self.env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(self.template_dir),
            autoescape=jinja2.select_autoescape(['html', 'xml'])
        )
    
    def generate_investigation_report(
        self,
        case_data: Dict[str, Any],
        osint_results: List[Dict],
        network_data: Dict,
        output_format: str = "html"
    ) -> str:
        """
        Generate investigation report
        """
        report_data = {
            "generated_at": datetime.utcnow().isoformat(),
            "case": case_data,
            "osint_summary": self._summarize_osint(osint_results),
            "network_summary": self._summarize_network(network_data),
            "findings": osint_results,
            "recommendations": self._generate_recommendations(osint_results)
        }
        
        if output_format == "html":
            return self._generate_html_report(report_data)
        elif output_format == "json":
            import json
            return json.dumps(report_data, indent=2)
        else:
            raise ValueError(f"Unsupported format: {output_format}")
    
    def _summarize_osint(self, results: List[Dict]) -> Dict[str, Any]:
        """Summarize OSINT findings"""
        total_findings = sum(len(r.get("findings", [])) for r in results)
        platforms_found = set()
        risk_scores = []
        
        for result in results:
            for finding in result.get("findings", []):
                if finding.get("platform"):
                    platforms_found.add(finding["platform"])
            if "risk_score" in result:
                risk_scores.append(result["risk_score"])
        
        return {
            "total_targets": len(results),
            "total_findings": total_findings,
            "unique_platforms": len(platforms_found),
            "platforms": list(platforms_found),
            "average_risk_score": sum(risk_scores) / len(risk_scores) if risk_scores else 0,
            "high_risk_count": sum(1 for r in results if r.get("risk_score", 0) > 0.7)
        }
    
    def _summarize_network(self, network_data: Dict) -> Dict[str, Any]:
        """Summarize network analysis"""
        nodes = network_data.get("nodes", [])
        edges = network_data.get("edges", [])
        
        return {
            "total_entities": len(nodes),
            "total_relationships": len(edges),
            "entity_types": len(set(n.get("group") for n in nodes)),
            "density": len(edges) / (len(nodes) * (len(nodes) - 1)) if len(nodes) > 1 else 0
        }
    
    def _generate_recommendations(self, results: List[Dict]) -> List[str]:
        """Generate investigation recommendations"""
        recommendations = []
        
        high_risk = [r for r in results if r.get("risk_score", 0) > 0.7]
        if high_risk:
            recommendations.append(
                f"Priority investigation required for {len(high_risk)} high-risk targets"
            )
        
        # Check for financial indicators
        financial_findings = [
            f for r in results for f in r.get("findings", [])
            if f.get("platform") in ["paytm", "phonepe", "gpay", "paypal"]
        ]
        if financial_findings:
            recommendations.append(
                "Financial transaction analysis recommended - multiple payment platforms detected"
            )
        
        # Check for encrypted comms
        encrypted = [
            f for r in results for f in r.get("findings", [])
            if f.get("platform") in ["telegram", "signal", "wickr"]
        ]
        if encrypted:
            recommendations.append(
                "Encrypted communication platforms detected - consider device forensics"
            )
        
        return recommendations
    
    def _generate_html_report(self, data: Dict) -> str:
        """Generate HTML report"""
        template = self.env.get_template("report_template.html")
        return template.render(**data)