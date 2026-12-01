import { describe, expect, it } from 'vitest'
import { validateReproductionCatalog, validateReproductionForecast } from '../src/api/reproduction'

const identity={datasetId:'traffic',cityId:'chicago',sourceType:'official_public_historical',timezone:'America/Chicago',unit:'km/h'}
const metrics={mse:1,rmse:1,mae:0.5,r2:-0.4,sampleCount:14}
function forecast() {
  const candidates=Object.fromEntries(['naive','seasonal7','random_forest','xgboost'].map(k=>[k,{...metrics}]))
  return {tasks:[],release:{...identity,dataAsOf:'2025-03-31',dataCutoff:'2025-04-01',metrics:{...metrics},evaluation:{validation:candidates,test:candidates},predictions:Array.from({length:7},(_,i)=>({date:`2025-04-0${i+1}`,value:30+i}))}}
}
describe('source-aware reproduction responses',()=>{
  it('rejects an inconsistent metric unit and unknown source identity',()=>{
    const row={...identity,id:'traffic',name:'Chicago',cityName:'芝加哥',metric:'speedKmh',minDate:'2025-01-01',maxDate:'2025-03-31',observationCount:100}
    expect(validateReproductionCatalog({datasets:[row]}).datasets).toHaveLength(1)
    expect(()=>validateReproductionCatalog({datasets:[{...row,unit:'指数'}]})).toThrow()
    expect(()=>validateReproductionCatalog({datasets:[{...row,sourceType:'invented'}]})).toThrow()
  })
  it('preserves negative and undefined R² while rejecting repeated future dates',()=>{
    const value=forecast()
    expect(validateReproductionForecast(value)).toBe(value)
    ;(value.release.metrics as Record<string,unknown>).r2=null
    expect(validateReproductionForecast(value)).toBe(value)
    value.release.predictions[1]!.date='2025-04-01'
    expect(()=>validateReproductionForecast(value)).toThrow()
  })
})
