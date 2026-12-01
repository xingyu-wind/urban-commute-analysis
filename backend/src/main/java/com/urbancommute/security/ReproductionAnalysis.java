package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.*;
import java.time.temporal.WeekFields;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Source-specific units and local calendar, without changing the original traffic contract. */
@Service
public class ReproductionAnalysis {
    final JdbcTemplate jdbc; final ObjectMapper mapper;
    public ReproductionAnalysis(JdbcTemplate jdbc,ObjectMapper mapper) { this.jdbc=jdbc; this.mapper=mapper; }
    JsonNode parse(Object value) { try { return mapper.readTree(value.toString()); } catch(Exception e) { throw new OperationFailure(503,"INVALID_STORED_STATE"); } }
    public Map<String,Object> dataset(String id) {
        var rows=jdbc.queryForList("SELECT metadata,quality,input_sha256 FROM reproduction_dataset WHERE id=?",id);
        if(rows.isEmpty()) throw new OperationFailure(404,"DATASET_NOT_FOUND");
        Map<String,Object> out=mapper.convertValue(parse(rows.getFirst().get("metadata")),new com.fasterxml.jackson.core.type.TypeReference<>(){});
        if(Boolean.FALSE.equals(out.get("active")))throw new OperationFailure(409,"DATASET_SUPERSEDED");
        out.put("quality",parse(rows.getFirst().get("quality"))); out.put("inputSha256",rows.getFirst().get("input_sha256"));
        var bounds=jdbc.queryForMap("SELECT MIN(local_date) minDate,MAX(local_date) maxDate,COUNT(*) observationCount FROM reproduction_observation WHERE dataset_id=? AND withdrawn=FALSE",id);
        bounds.replaceAll((k,v)->v instanceof java.sql.Date ? v.toString():v); out.putAll(bounds);
        out.put("from",bounds.get("minDate")); out.put("to",bounds.get("maxDate")); return out;
    }
    public Object catalog() {
        Map<String,Map<String,Object>> bounds=new HashMap<>();for(var row:jdbc.queryForList("SELECT dataset_id,MIN(local_date) minDate,MAX(local_date) maxDate,COUNT(*) observationCount FROM reproduction_observation WHERE withdrawn=FALSE GROUP BY dataset_id"))bounds.put(row.get("dataset_id").toString(),row);
        var out=new ArrayList<Map<String,Object>>();for(var row:jdbc.queryForList("SELECT id,metadata FROM reproduction_dataset WHERE COALESCE(JSON_EXTRACT(metadata,'$.active'),TRUE)<>FALSE ORDER BY CASE WHEN id LIKE 'REF%HISTORY' THEN 0 ELSE 1 END,id")){
            Map<String,Object> meta=mapper.convertValue(parse(row.get("metadata")),new com.fasterxml.jackson.core.type.TypeReference<>(){});var b=bounds.get(row.get("id").toString());if(b!=null)for(String k:List.of("minDate","maxDate","observationCount"))meta.put(k,b.get(k) instanceof java.sql.Date?b.get(k).toString():b.get(k));meta.put("from",meta.get("minDate"));meta.put("to",meta.get("maxDate"));out.add(meta);
        }return Map.of("datasets",out);
    }
    List<JsonNode> observations(String id,String from,String to) {
        LocalDate start,end;try{
            start=from==null||from.isBlank()?LocalDate.of(1900,1,1):LocalDate.parse(from);
            end=to==null||to.isBlank()?LocalDate.of(2200,1,1):LocalDate.parse(to);
        }catch(java.time.format.DateTimeParseException e){throw new OperationFailure(400,"INVALID_DATE_RANGE");}
        if(end.isBefore(start)) throw new OperationFailure(400,"INVALID_DATE_RANGE");
        boolean unknownLength=unverifiedLength(id);
        return jdbc.query("SELECT payload FROM reproduction_observation WHERE dataset_id=? AND local_date>=? AND local_date<=? AND withdrawn=FALSE ORDER BY local_date,observed_at,id",(rs,i)->physicalView(parse(rs.getString(1)),unknownLength),id,start,end);
    }
    boolean unverifiedLength(String id) {
        var meta=jdbc.queryForList("SELECT metadata FROM reproduction_dataset WHERE id=?",id);
        if(meta.isEmpty())return false;var node=parse(meta.getFirst().get("metadata"));
        return node.path("sourceType").asText().equals("teacher_reference_unverified")&&!node.path("lengthUnitVerification").asText().equals("verified");
    }
    JsonNode physicalView(JsonNode payload,boolean unknownLength) {
        if(!unknownLength)return payload;
        // Correct the API interpretation without rewriting an immutable stored source row.
        var view=(com.fasterxml.jackson.databind.node.ObjectNode)payload.deepCopy();
        for(String key:List.of("lengthKm","congestedLengthKm","travelTimeSeconds"))view.putNull(key);
        return view;
    }
    String family(JsonNode meta) {
        String logical=meta.path("logicalDatasetId").asText(meta.path("id").asText()).replaceFirst("_V[0-9]+$","");
        return meta.path("taskFamily").asText(logical.substring(logical.lastIndexOf('_')+1));
    }
    static Double number(JsonNode n,String key) { return n.hasNonNull(key)&&n.get(key).isNumber()?n.get(key).asDouble():null; }
    String metric(Map<String,Object> d) {
        String m=String.valueOf(d.get("metric")).toLowerCase(Locale.ROOT);
        return m.contains("volume")||m.contains("flow")?"volume":m.contains("speed")?"speedKmh":"congestionIndex";
    }
    class Aggregate {
        long count=0; double valueSum=0,speedSum=0,travelSum=0; long valueCount=0,speedCount=0,travelCount=0;
        void add(JsonNode r,String metric) { long n=Math.max(1,r.path("sampleCount").asInt(1));count+=n;
            Double v=number(r,metric),s=number(r,"speedKmh"),t=number(r,"travelTimeSeconds");
            if(v!=null){valueSum+=v*n;valueCount+=n;} if(s!=null){speedSum+=s*n;speedCount+=n;} if(t!=null){travelSum+=t*n;travelCount+=n;}
        }
        Map<String,Object> result(String key,Object id) { var out=new LinkedHashMap<String,Object>();out.put(key,id);out.put("count",count);out.put("value",valueCount==0?null:valueSum/valueCount);out.put("speed",speedCount==0?null:speedSum/speedCount);out.put("travelMinutes",travelCount==0?null:travelSum/travelCount/60);return out; }
    }
    List<Map<String,Object>> group(List<JsonNode> rows,String metric,java.util.function.Function<JsonNode,String> key,String label) {
        Map<String,Aggregate> groups=new TreeMap<>(); for(var r:rows){String k=key.apply(r);if(k!=null)groups.computeIfAbsent(k,x->new Aggregate()).add(r,metric);}
        return groups.entrySet().stream().map(e->e.getValue().result(label,e.getKey())).toList();
    }
    boolean severe(JsonNode r,String metric) { Double v=number(r,metric); return v!=null&&(metric.equals("congestionIndex")?v>1.8:metric.equals("speedKmh")&&v<15); }
    Map<String,JsonNode> entities(String id) { var out=new HashMap<String,JsonNode>();jdbc.query("SELECT metadata FROM reproduction_entity WHERE dataset_id=?",rs->{var n=parse(rs.getString(1));out.put(n.path("targetType").asText()+":"+n.path("id").asText(),n);},id);return out; }
    List<Map<String,Object>> spatial(List<JsonNode> rows,String metric,String kind,Map<String,JsonNode> entities) {
        var out=group(rows.stream().filter(r->r.path("targetType").asText().equals(kind)).toList(),metric,r->r.path("targetId").asText(),"id");
        for(var item:out){ var entity=entities.get(kind+":"+item.get("id")); item.put("name",entity==null?item.get("id"):entity.path("name").asText(item.get("id").toString()));
            if(entity!=null)for(String key:List.of("longitude","latitude","endLongitude","endLatitude","lengthKm","parentId","regionId","regionIds","regionAssociation","geometry","coordinates","coordinateSystem"))if(entity.hasNonNull(key))item.put(key,mapper.convertValue(entity.get(key),Object.class));
            if(!item.containsKey("regionId")&&item.get("parentId")!=null)item.put("regionId",item.get("parentId"));
            if(entity!=null&&entity.path("coordinates").isArray()&&entity.path("coordinates").size()>1){var coords=entity.path("coordinates");var start=coords.get(0);var end=coords.get(coords.size()-1);item.put("longitude",start.get(0).asDouble());item.put("latitude",start.get(1).asDouble());item.put("endLongitude",end.get(0).asDouble());item.put("endLatitude",end.get(1).asDouble());}
            if(!"WGS84".equals(item.get("coordinateSystem"))){item.remove("longitude");item.remove("latitude");item.remove("coordinates");}
            var samples=rows.stream().filter(r->r.path("targetType").asText().equals(kind)&&r.path("targetId").asText().equals(item.get("id"))).toList();
            if(item.get("lengthKm")==null)samples.stream().map(r->number(r,"lengthKm")).filter(Objects::nonNull).findFirst().ifPresent(km->item.put("lengthKm",km));
            if(item.get("travelMinutes")==null&&item.get("lengthKm") instanceof Number length&&item.get("speed") instanceof Number speed&&speed.doubleValue()>0)item.put("travelMinutes",length.doubleValue()/speed.doubleValue()*60);
        } return out;
    }
    public Map<String,Object> analysis(String id,String from,String to) {
        var d=dataset(id);String m=metric(d);var rows=observations(id,from,to);var es=entities(id);
        String start=from==null||from.isBlank()?Objects.toString(d.get("minDate"),null):from;
        String end=to==null||to.isBlank()?Objects.toString(d.get("maxDate"),null):to;
        var roadRows=rows;var hourlyRows=rows;
        var coverage=new ArrayList<Map<String,Object>>();
        // Same-source Chicago studies share a workspace, each panel retains its actual coverage.
        if(Objects.toString(d.getOrDefault("logicalDatasetId",id)).equals("CHICAGO_DAILY")) {
            String hours=Objects.toString(d.getOrDefault("linkedHourlyDatasetId","CHICAGO_HOURLY"));
            String roadDataset=Objects.toString(d.getOrDefault("linkedRoadDatasetId","CHICAGO_ROADS_7D"));
            hourlyRows=observations(hours,start,end);
            roadRows=observations(roadDataset,start,end);es.putAll(entities(roadDataset));
            coverage.add(Map.of("topic","小时规律","datasetId",hours,"from","2025-02-01","to","2025-02-28"));
            coverage.add(Map.of("topic","道路运行","datasetId",roadDataset,"from","2025-02-01","to","2025-02-07"));
        }
        // Different grains belong to different datasets; no snapshot copied into history.
        var total=new Aggregate();rows.forEach(r->total.add(r,m));var summary=total.result("datasetId",id);
        summary.put("observations",rows.size());summary.put("meanValue",summary.get("value"));summary.put("meanSpeed",summary.get("speed"));
        double severeSpeed=d.get("severeSpeedKmh") instanceof Number n?n.doubleValue():16.09344;
        double congestedSpeed=d.get("congestedSpeedKmh") instanceof Number n?n.doubleValue():32.18688;
        java.util.function.Predicate<JsonNode> isSevere=r->{Double v=number(r,m);return v!=null&&(m.equals("congestionIndex")?v>1.8:m.equals("speedKmh")&&v<severeSpeed);};
        var severe=group(rows.stream().filter(isSevere).toList(),m,r->r.path("localDate").asText(),"date");
        for(var point:severe)point.put("count",rows.stream().filter(isSevere).filter(r->r.path("localDate").asText().equals(point.get("date"))).map(r->r.path("targetType").asText()+":"+r.path("targetId").asText()).distinct().count());
        long severeCount=rows.stream().filter(isSevere).map(r->r.path("targetType").asText()+":"+r.path("targetId").asText()).distinct().count();summary.put("severeCount",severeCount);
        var daily=group(rows,m,r->r.path("localDate").asText(),"date");
        var regions=spatial(rows,m,"REGION",es);var roads=spatial(roadRows,m,"ROAD",es);
        var slowest=new ArrayList<>(regions);slowest.removeIf(r->r.get("speed")==null);slowest.sort(Comparator.comparingDouble(r->((Number)r.get("speed")).doubleValue()));
        var weekdays=group(rows,m,r->LocalDate.parse(r.path("localDate").asText()).getDayOfWeek().getValue()>=6?"周末":"工作日","kind");
        boolean enoughHours=hourlyRows.stream().map(r->r.path("localDate").asText()).distinct().count()>1;
        var hourInput=hourlyRows.stream().filter(r->r.path("grain").asText().equals("HOUR")||enoughHours&&r.hasNonNull("observedAt")).toList();
        java.util.function.Function<JsonNode,String> hourKey=r->{String at=r.path("observedAt").asText();try{return String.format("%02d",LocalDateTime.parse(at.substring(0,19)).getHour());}catch(Exception e){return null;}};
        var hourly=group(hourInput,m,hourKey,"hour");
        var hourlyWeekdays=new ArrayList<Map<String,Object>>();for(String kind:List.of("工作日","周末")) {
            var sub=hourInput.stream().filter(r->(LocalDate.parse(r.path("localDate").asText()).getDayOfWeek().getValue()>=6?"周末":"工作日").equals(kind)).toList();
            for(var item:group(sub,m,hourKey,"hour")){item.put("kind",kind);hourlyWeekdays.add(item);}
        }
        var peaks=group(hourInput,m,r->{String key=hourKey.apply(r);if(key==null)return null;int h=Integer.parseInt(key);return h>=7&&h<10?"早高峰":h>=16&&h<19?"晚高峰":"平峰";},"kind");
        // Per time slice: each road counted once; length ratio never sums repeated road lengths across time.
        Map<String,Map<String,JsonNode>> slices=new TreeMap<>();for(var r:roadRows)if(r.path("targetType").asText().equals("ROAD"))slices.computeIfAbsent(r.path("observedAt").asText(r.path("localDate").asText()),x->new TreeMap<>()).put(r.path("targetId").asText(),r);
        List<Map<String,Object>> mileage=new ArrayList<>();for(var entry:slices.entrySet()){double length=0,congested=0;for(var r:entry.getValue().values()){Double km=number(r,"lengthKm"),s=number(r,"speedKmh");if(km!=null&&km>0&&s!=null){length+=km;if(s<congestedSpeed)congested+=km;}}if(length>0)mileage.add(Map.of("time",entry.getKey(),"totalKm",length,"congestedKm",congested,"ratio",congested/length));}
        summary.put("congestedMileageRatio",mileage.isEmpty()?null:mileage.getLast().get("ratio"));
        double actual=0,reference=0;for(var r:roadRows){Double km=number(r,"lengthKm"),speed=number(r,"speedKmh");if(km!=null&&km>0&&speed!=null&&speed>0){actual+=km/speed;reference+=km/40.0;}}
        summary.put("delayRatio",reference>0?actual/reference:null);
        var roadMetric=m;var severeInput=roadRows.isEmpty()?rows:roadRows;
        var severeWeekly=distinctSevere(severeInput,isSevere,true);var severeMonthly=distinctSevere(severeInput,isSevere,false);
        var latestRoads=new ArrayList<Map<String,Object>>();var latestById=new LinkedHashMap<String,JsonNode>();for(var r:roadRows)if(r.path("targetType").asText().equals("ROAD"))latestById.put(r.path("targetId").asText(),r);
        for(var r:latestById.values()){var item=new LinkedHashMap<String,Object>();String tid=r.path("targetId").asText();var entity=es.get("ROAD:"+tid);item.put("id",tid);item.put("name",entity==null?tid:entity.path("name").asText());item.put("observedAt",r.path("observedAt").asText(r.path("localDate").asText()));item.put("speed",number(r,"speedKmh"));item.put("value",number(r,roadMetric));item.put("grade",isSevere.test(r)?"严重拥堵":number(r,"speedKmh")!=null&&number(r,"speedKmh")<congestedSpeed?"缓行":"畅通");latestRoads.add(item);}
        latestRoads.sort(Comparator.comparing(r->r.get("observedAt").toString(),Comparator.reverseOrder()));
        var out=new LinkedHashMap<String,Object>();out.put("dataset",d);out.put("summary",summary);out.put("daily",daily);out.put("regions",regions);out.put("roads",roads);out.put("slowestRegions",slowest.stream().limit(20).toList());out.put("hourly",hourly);out.put("weekdays",weekdays);out.put("weekPattern",weekdays);out.put("mileage",mileage);out.put("efficiency",regions);out.put("severe",severe);
        out.put("weekly",group(rows,m,r->{var date=LocalDate.parse(r.path("localDate").asText());return date.get(WeekFields.ISO.weekBasedYear())+"-W"+String.format("%02d",date.get(WeekFields.ISO.weekOfWeekBasedYear()));},"period"));
        out.put("monthly",group(rows,m,r->r.path("localDate").asText().substring(0,7),"period"));
        out.put("latest",daily.isEmpty()?null:daily.getLast());out.put("map",roads.isEmpty()?regions:roads);out.put("durationCorrelation",correlation(group(roadRows,m,r->r.path("localDate").asText(),"date")));
        out.put("hourlyWeekdays",hourlyWeekdays);out.put("peaks",peaks);out.put("severeWeekly",severeWeekly);out.put("severeMonthly",severeMonthly);out.put("latestRoads",latestRoads);out.put("coverage",coverage);
        out.put("comparison",comparison(d,start,end));out.put("slowestRegionsGlobal",globalSlowest(d,start,end));return out;
    }
    List<Map<String,Object>> globalSlowest(Map<String,Object> d,String start,String end) {
        String taskFamily=family(mapper.valueToTree(d)),field=metric(d);
        if(!field.equals("speedKmh")&&!field.equals("congestionIndex"))return List.of();
        String speed="CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(o.payload,'$.speedKmh')),'null') AS DOUBLE)";
        String value="CAST(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(o.payload,'$."+field+"')),'null') AS DOUBLE)";
        String familySql="COALESCE(JSON_UNQUOTE(JSON_EXTRACT(d.metadata,'$.taskFamily')),SUBSTRING_INDEX(REGEXP_REPLACE(COALESCE(JSON_UNQUOTE(JSON_EXTRACT(d.metadata,'$.logicalDatasetId')),d.id),'_V[0-9]+$',''),'_',-1))";
        return jdbc.queryForList("SELECT o.dataset_id datasetId,o.target_id id,MAX(JSON_UNQUOTE(JSON_EXTRACT(e.metadata,'$.name'))) name,MAX(JSON_UNQUOTE(JSON_EXTRACT(d.metadata,'$.cityName'))) city,SUM("+speed+"*o.sample_count)/SUM(o.sample_count) speed,SUM("+value+"*o.sample_count)/SUM(o.sample_count) value,SUM(o.sample_count) count FROM reproduction_observation o JOIN reproduction_dataset d ON d.id=o.dataset_id JOIN reproduction_entity e ON e.dataset_id=o.dataset_id AND e.id=o.target_id AND e.kind=o.target_type WHERE o.target_type='REGION' AND o.withdrawn=FALSE AND o.local_date>=? AND o.local_date<=? AND "+speed+" IS NOT NULL AND JSON_UNQUOTE(JSON_EXTRACT(d.metadata,'$.sourceType'))=? AND JSON_UNQUOTE(JSON_EXTRACT(d.metadata,'$.metric'))=? AND "+familySql+"=? AND COALESCE(JSON_EXTRACT(d.metadata,'$.active'),TRUE)<>FALSE GROUP BY o.dataset_id,o.target_id ORDER BY speed,o.dataset_id,o.target_id LIMIT 20",start,end,d.get("sourceType"),d.get("metric"),taskFamily);
    }
    List<Map<String,Object>> distinctSevere(List<JsonNode> rows,java.util.function.Predicate<JsonNode> condition,boolean week) {
        Map<String,Set<String>> grouped=new TreeMap<>();for(var r:rows){LocalDate date=LocalDate.parse(r.path("localDate").asText());String key=week?date.get(WeekFields.ISO.weekBasedYear())+"-W"+String.format("%02d",date.get(WeekFields.ISO.weekOfWeekBasedYear())):date.toString().substring(0,7);var set=grouped.computeIfAbsent(key,x->new HashSet<>());if(condition.test(r))set.add(r.path("targetType").asText()+":"+r.path("targetId").asText());}
        return grouped.entrySet().stream().map(e->{Map<String,Object> r=new LinkedHashMap<>();r.put("period",e.getKey());r.put("count",e.getValue().size());return r;}).toList();
    }
    private Object comparison(Map<String,Object> d,String start,String end) {
        String taskFamily=family(mapper.valueToTree(d));List<Map<String,Object>> out=new ArrayList<>();
        for(var row:jdbc.queryForList("SELECT id,metadata FROM reproduction_dataset WHERE COALESCE(JSON_EXTRACT(metadata,'$.active'),TRUE)<>FALSE")){var meta=parse(row.get("metadata"));var id=row.get("id").toString();if(!meta.path("sourceType").asText().equals(d.get("sourceType"))||!meta.path("metric").asText().equals(d.get("metric"))||!family(meta).equals(taskFamily))continue;var samples=observations(id,start,end);if(samples.isEmpty())continue;
            String latest=samples.getLast().path("localDate").asText();var a=new Aggregate();samples.stream().filter(r->r.path("localDate").asText().equals(latest)).forEach(r->a.add(r,metric(d)));var result=a.result("city",meta.path("cityName").asText());result.put("datasetId",id);result.put("date",latest);out.add(result);}return out;
    }
    private Object correlation(List<Map<String,Object>> rows) {
        var pairs=rows.stream().filter(r->r.get("value") instanceof Number&&r.get("travelMinutes") instanceof Number).toList();
        double sx=0,sy=0,sxx=0,syy=0,sxy=0;for(var r:pairs){double x=((Number)r.get("value")).doubleValue(),y=((Number)r.get("travelMinutes")).doubleValue();sx+=x;sy+=y;sxx+=x*x;syy+=y*y;sxy+=x*y;}int n=pairs.size();double den=Math.sqrt((n*sxx-sx*sx)*(n*syy-sy*sy));var out=new HashMap<String,Object>();out.put("count",n);out.put("correlation",n<3||den<=0?null:(n*sxy-sx*sy)/den);return out;
    }
    public Object records(String id,String kind,int page,String q) {
        dataset(id);if(page<1||page>100000||q!=null&&q.length()>256||!Set.of("ALL","CITY","REGION","ROAD","DAILY","HOURLY","HISTORY","TOP","TREND").contains(kind))throw new OperationFailure(400,"INVALID_PAGE");
        if(kind.equals("TOP")||kind.equals("TREND")){
            var computed=analysis(id,null,null);@SuppressWarnings("unchecked") var values=(List<Map<String,Object>>)computed.get(kind.equals("TOP")?"slowestRegionsGlobal":"daily");
            var filtered=values.stream().filter(r->q==null||q.isBlank()||r.values().stream().anyMatch(v->v!=null&&v.toString().contains(q))).toList();
            var items=filtered.stream().skip((long)(page-1)*50).limit(50).map(r->{var copy=new LinkedHashMap<>(r);copy.put("revisable",false);return copy;}).toList();return Map.of("items",items,"total",filtered.size(),"page",page,"pageSize",50);
        }
        String clause=" dataset_id=?";var args=new ArrayList<Object>();args.add(id);
        if(!kind.equals("ALL")){clause+=" AND (target_type=? OR JSON_UNQUOTE(JSON_EXTRACT(payload,'$.grain'))=?)";args.add(kind);args.add(kind.equals("DAILY")||kind.equals("HISTORY")?"DAY":kind.equals("HOURLY")?"HOUR":kind);}
        if(q!=null&&!q.isBlank()){clause+=" AND (target_id LIKE ? OR observed_at LIKE ? OR target_id IN (SELECT id FROM reproduction_entity WHERE dataset_id=? AND JSON_UNQUOTE(JSON_EXTRACT(metadata,'$.name')) LIKE ?))";args.add("%"+q+"%");args.add("%"+q+"%");args.add(id);args.add("%"+q+"%");}
        long count=jdbc.queryForObject("SELECT COUNT(*) FROM reproduction_observation WHERE"+clause,Long.class,args.toArray());args.add((page-1)*50);
        boolean unknownLength=unverifiedLength(id);
        var items=jdbc.query("SELECT id,payload,withdrawn FROM reproduction_observation WHERE"+clause+" ORDER BY local_date DESC,id LIMIT 50 OFFSET ?",(rs,i)->{var n=(com.fasterxml.jackson.databind.node.ObjectNode)physicalView(parse(rs.getString(2)),unknownLength);n.put("id",rs.getString(1));n.put("withdrawn",rs.getBoolean(3));return n;},args.toArray());
        return Map.of("items",items,"total",count,"page",page,"pageSize",50);
    }
}
