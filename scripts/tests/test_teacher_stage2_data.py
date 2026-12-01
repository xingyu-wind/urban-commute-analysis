import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('teacher_data_prepare',Path(__file__).parents[1]/'teacher_data_prepare.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def regions():
    return {'8':dict(west=-87.67459,east=-87.619112,south=41.910561,north=41.960669)}

def test_official_region8_contains_road127_both_endpoints():
    assert module.chicago_region_membership([[-87.6686743455,41.9469890515],[-87.6688650541,41.9542892901]],regions())==['8']

def test_crossing_segment_is_not_assigned_by_midpoint_or_nearest_region():
    assert module.chicago_region_membership([[-87.68,41.94],[-87.66,41.94]],regions())==[]

def test_multiple_official_rectangles_remain_explicit_and_stably_sorted():
    bounds=regions();bounds['3']=bounds['8'].copy()
    assert module.chicago_region_membership([[-87.668,41.94],[-87.667,41.95]],bounds)==['3','8']

def test_boundary_is_inclusive_but_missing_geometry_has_no_invented_membership():
    assert module.chicago_region_membership([[-87.67459,41.910561],[-87.619112,41.960669]],regions())==['8']
    assert module.chicago_region_membership([],regions())==[]
