
export interface ClassSummary {
  id: number
  name: string
  grade: string | null
  color: string
  sort_order: number
  student_count: number
  average_score: number
  preview_species: string[]
  created_at: string
  updated_at: string
  archived: boolean
  archived_at: string | null
  weekly_coverage: number
}

export interface Student {
  id: number
  class_id: number
  name: string
  student_no: string | null
  seat_no: number | null
  score: number
  growth: number
  weekly_score: number
  level: number
  stage: string
  pet_state: 'idle' | 'curious' | 'happy' | 'sleepy' | 'sad'
  state_word: string
  mood: 'happy' | 'neutral' | 'sad'
  score_percent: number
  pet_id: number
  pet_name: string
  personality_tags: PersonalityTag[]
  species: 'cat' | 'dog' | 'rabbit' | 'panda' | 'fox' | 'dragon'
  species_name: string
  best_level: number
  can_switch_pet: boolean
  divine_unlocked: boolean
  is_present: boolean
  group_id: number | null
  seat_row: number | null
  seat_col: number | null
  last_picked_at: string | null
  updated_at: string
}

export interface ScoreEvent {
  id: number
  class_id: number
  student_id: number
  delta: number
  score_before: number
  score_after: number
  reason: string | null
  created_at: string
  undone_at: string | null
  growth_gain: number
  pet_instance_id: number | null
}

export interface PersonalityTag {
  tag: string
  count: number
  basis: string
}

export interface PetInstanceInfo {
  id: number
  species: string
  species_name: string
  name: string
  status: 'active' | 'graduated'
  growth: number
  level: number
  best_level: number
  created_at: string
  graduated_at: string | null
}

export interface HistoryPage {
  student_id: number
  page: number
  page_size: number
  total: number
  has_more: boolean
  events: ScoreEvent[]
}

export interface ScoreResponse {
  student: Student
  event: ScoreEvent
  growth_gain: number
  daily_cap_reached: boolean
  level_up: boolean
  stage_changed: boolean
  can_undo: boolean
  weekly_event?: WeeklyEventInfo
  event_just_completed?: boolean
}

export interface PetSpeciesInfo {
  id: string
  name: string
  type: 'normal' | 'divine'
}

export interface PetCatalog {
  level_thresholds: number[]
  stage_names: string[]
  species: PetSpeciesInfo[]
}

export interface CollectionItem {
  species: 'cat' | 'dog' | 'rabbit' | 'panda' | 'fox' | 'dragon'
  name: string
  type: 'normal' | 'divine'
  best_level: number
  is_current: boolean
  unlocked: boolean
}

export interface Collection {
  student_id: number
  current_species: string
  current_pet: PetInstanceInfo
  graduated_pets: PetInstanceInfo[]
  personality_tags: PersonalityTag[]
  can_switch_pet: boolean
  divine_unlocked: boolean
  items: CollectionItem[]
}

export interface SwitchPetResponse {
  student: Student
  previous_species: string
  previous_species_name: string
  previous_best_level: number
  graduated: boolean
  message: string
}

export interface RollcallResponse {
  student: Student
  pool_size: number
  mode: string
}

export interface DisplayData {
  class: ClassSummary
  students: Student[]
  groups: GroupInfo[]
  weekly_event: WeeklyEventInfo
  garden_elements: GardenElementInfo[]
  honor_pets: HonorPet[]
  server_time: string
}

export interface SettingsData {
  motion_pref: 'system' | 'reduced'
  display_sort: 'seat'
  last_class_id: number | null
  class_sorts: Record<string, string>
  version: string
  build_time: string
  portable: boolean
  data_location: string
  startup_notice: string | null
  backup_reminder_due: boolean
  last_export_at: string | null
}

export interface BackupInfo {
  filename: string
  size_bytes: number
  modified_at: string | null
  valid: boolean
  class_count: number | null
  student_count: number | null
}

export interface BulkPreviewItem {
  line: number
  reason?: string
  text?: string
  name?: string
  student_no?: string | null
  seat_no?: number | null
}

export interface BulkResult {
  preview: boolean
  created: Array<Student | BulkPreviewItem>
  skipped: BulkPreviewItem[]
  errors: BulkPreviewItem[]
}

export interface StudentDetail {
  student: Student
  recent_events: ScoreEvent[]
}
// ---- P2 班级生态 ----
export interface GroupInfo {
  id: number
  class_id: number
  name: string
  color: string
  sort_order: number
  member_ids: number[]
  stage_index?: number
  stage?: number
  stage_name: string
  stage_progress: number
  reached: boolean
  term_stars?: number
}

export interface WeeklyEventInfo {
  week_start: string
  template_id: string
  name: string
  icon: string
  goal_text: string
  element: string
  disabled: boolean
  swaps_left: number
  completed: boolean
  progress_ratio: number
  current: number
  target: number
  remaining: number
  parts: Array<{ label: string; current: number; target: number; done: boolean }>
  student_count: number
}

export interface GardenElementInfo {
  key: string
  level: number
}

export interface EcologyData {
  groups: GroupInfo[]
  weekly_event: WeeklyEventInfo
  garden_elements: GardenElementInfo[]
}

export interface FairnessItem {
  key: string
  kind: 'unseen' | 'unpicked' | 'care'
  student_id: number
  student_name: string
  text: string
}

export interface RitualHonor {
  category: string
  title: string
  student: Student
  count: number
}

export interface RitualData {
  week_start: string
  weekly_event: WeeklyEventInfo
  garden_elements: GardenElementInfo[]
  groups: GroupInfo[]
  reached_groups: GroupInfo[]
  honors: RitualHonor[]
  graduations: Student[]
  next_event: { template_id: string; name: string; icon: string; goal_text: string }
  coverage: { honored: number; total: number; ratio: number }
  already_recorded: boolean
}

export interface BatchScoreResponse {
  count: number
  event_ids: number[]
  students: Student[]
  weekly_event: WeeklyEventInfo
  event_just_completed: boolean
}

// ---- P3 数据复利 ----
export interface WeeklyReport {
  class: ClassSummary
  week_start: string
  student_count: number
  positive_events: number
  praised_count: number
  coverage_ratio: number
  categories: Array<{ key: string; name: string; count: number }>
  top_reasons: Array<{ reason: string; count: number }>
  concentration: { top_share: number; note: string | null }
  unseen: Array<{ id: number; name: string }>
  weekly_event: WeeklyEventInfo
  groups: GroupInfo[]
  garden_elements: GardenElementInfo[]
}

export interface ParentSheet {
  student: { id: number; name: string }
  class_name: string
  pet: { species: string; species_name: string; name: string; level: number; stage: string; growth: number }
  personality_tags: PersonalityTag[]
  total_praise: number
  top_reasons: Array<{ reason: string; count: number }>
  categories: Array<{ key: string; name: string; count: number }>
  weekly_curve: Array<{ week_start: string; count: number }>
  highlights: Array<{ reason: string; created_at: string }>
  companions: PetInstanceInfo[]
  honors: Array<{ title: string; week_start: string }>
}

export interface HonorPet {
  id: number
  student_name: string
  species: string
  pet_name: string
  level: number
}
