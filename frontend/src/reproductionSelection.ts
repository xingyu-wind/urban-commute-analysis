export type SpatialKind = 'REGION' | 'ROAD'
export interface SpatialSelection { kind: SpatialKind; id: string }
export interface RelatedRoad {
  id: string
  regionId?: string | null
  regionIds?: string[]
  parentId?: string | null
}

/** Entity types have distinct id namespaces; an equal string is not a relation. */
export function matchesRoadSelection(road: RelatedRoad, selection: SpatialSelection | null): boolean {
  if (!selection) return true
  if (selection.kind === 'ROAD') return road.id === selection.id
  const regions = Array.isArray(road.regionIds) ? road.regionIds : []
  return regions.includes(selection.id) || road.regionId === selection.id || road.parentId === selection.id
}
