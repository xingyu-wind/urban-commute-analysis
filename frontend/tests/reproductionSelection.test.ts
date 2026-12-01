import { describe, expect, it } from 'vitest'
import { matchesRoadSelection } from '../src/reproductionSelection'

describe('source-backed region to road selection',()=>{
  const road={id:'127',regionId:'8',regionIds:['8'],parentId:'8'}
  it('keeps a road whose verified region matches the selected region',()=>{
    expect(matchesRoadSelection(road,{kind:'REGION',id:'8'})).toBe(true)
    expect(matchesRoadSelection(road,{kind:'REGION',id:'1'})).toBe(false)
    expect(matchesRoadSelection(road,null)).toBe(true)
  })
  it('does not mistake equal road and region strings for a geographic relationship',()=>{
    expect(matchesRoadSelection({id:'8',regionIds:['9']},{kind:'REGION',id:'8'})).toBe(false)
    expect(matchesRoadSelection(road,{kind:'ROAD',id:'8'})).toBe(false)
    expect(matchesRoadSelection(road,{kind:'ROAD',id:'127'})).toBe(true)
  })
  it('accepts an explicit multiple-region membership but never guesses from missing fields',()=>{
    expect(matchesRoadSelection({id:'crossing',regionIds:['8','9']},{kind:'REGION',id:'9'})).toBe(true)
    expect(matchesRoadSelection({id:'127'},{kind:'REGION',id:'8'})).toBe(false)
    expect(matchesRoadSelection({id:'127',regionIds:'18' as unknown as string[]},{kind:'REGION',id:'8'})).toBe(false)
  })
})
