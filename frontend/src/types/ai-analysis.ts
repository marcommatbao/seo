export interface AIAnalysisResponse {
  success: boolean;
  analysis: {
    intent: string;
    audience: string;
    evaluation: string;
    strengths: string[];
    gaps: string[];
    recommended_sections: string[];
    keyword_opportunities: string[];
  };
  auto_fix: {
    suggested_h1: string;
    suggested_title: string;
    expected_impact: string;
  };
}
