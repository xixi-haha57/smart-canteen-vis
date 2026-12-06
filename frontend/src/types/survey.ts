export interface SurveyItem {
  label: string
  count: number
  denominator: number
  percent: number
}

export interface SurveyQuestion {
  type: 'single_choice' | 'multiple_choice' | 'applicable_sample'
  denominator?: number | null
  items: SurveyItem[]
}

export interface CampusSurvey {
  schema_version: '1.0.0'
  dataset_id: string
  source_type: 'survey'
  source_label: string
  survey_date: string
  sample_size: number
  notes: string[]
  questions: Record<string, SurveyQuestion>
  highlights: Record<string, SurveyItem>
}
