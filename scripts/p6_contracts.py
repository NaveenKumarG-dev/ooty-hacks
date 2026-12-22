"""Generate standalone JSON Schema 2020-12 documents alongside the original contracts."""

import json
from pathlib import Path
from fireline.integration import contracts as c

ROOT = Path("integration/phase6")
DEST = ROOT / "contracts"
READ = lambda p: json.loads(Path(p).read_text(encoding="utf8"))
S = {"type": "string"}
N = {"type": "number"}
I = {"type": "integer"}
B = {"type": "boolean"}
Z = {"type": "null"}
T = {"type": "string", "format": "date-time"}
ID = {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,100}$"}
V = {"enum": ["1.0.0", "1.1.0"]}
A = {"type": "object"}


def obj(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def arr(item, n=None):
    return dict(type="array", items=item, **({} if n is None else dict(minItems=n, maxItems=n)))


def grid(item):
    return arr(arr(item, 64), 64)


def maybe(x):
    return dict(anyOf=[x, Z])


def const(v):
    return {"const": v}


def fixed(*items):
    return dict(type="array", prefixItems=list(items), minItems=len(items), maxItems=len(items))


def schemas():
    generated = {
        k.__name__: k.model_json_schema()
        for k in [
            c.Settings,
            c.Environment,
            c.Scenario,
            c.Create,
            c.Prevent,
            c.Forecast,
            c.Proxy,
            c.Recorded,
            c.Update,
            c.Optimize,
            c.Intervention,
            c.Advance,
            c.Transition,
            c.Restore,
            c.Outage,
        ]
    }
    contain = READ("integration/contracts/contain_v1_1.schema.json")
    legacy = READ("tests/contracts/contain_v1.json")
    react = READ("tests/contracts/react_v1.json")
    defs = contain["$defs"]
    agent = defs["AgentState"]
    met = defs["ContainComparisonMetrics"]
    sp = c.Spatial.model_json_schema()
    resources = c.Resources.model_json_schema()
    cell = {"type": "integer", "minimum": 0, "maximum": 63}
    rc = arr(cell, 2)
    fc = obj(
        type=const("FeatureCollection"),
        crs_standard=const("EPSG:4326"),
        source_crs=const("EPSG:5070"),
        features=arr(
            obj(
                type=const("Feature"),
                id=maybe(S),
                properties=A,
                geometry=obj(
                    type={"enum": ["Polygon", "MultiPolygon", "LineString", "Point"]},
                    coordinates={"type": "array"},
                ),
            )
        ),
    )
    status = {"enum": ["initialized", "running", "paused", "stopped", "failed", "completed"]}
    counts = dict(
        step_index=I,
        simulation_time_min=N,
        simulation_timestamp_utc=T,
        burned_cells=I,
        burning_cells=I,
        burned_area_km2=N,
    )
    delta = obj(
        **counts,
        changed_cells=arr(fixed(cell, cell, {"enum": [0, 1, 2, 3, 4]}, maybe(N))),
        active_front_cells_rc=arr(rc),
        boundary_crossed=B,
    )
    state = obj(
        **counts,
        state_grid=grid({"enum": [0, 1, 2, 3, 4]}),
        arrival_time_min=grid(maybe(N)),
        burned_mask=grid(B),
        active_front_mask=grid(B),
        firebreak_mask=grid(B),
        retardant_damping=grid(N),
        water_moisture_bonus_pct=grid(N),
        active_front_cells=I,
        boundary_crossed=B,
        boundary_contact_steps=I,
    )
    common = dict(
        contract_version=V,
        scenario_id=ID,
        data_origin=const("simulation_generated"),
        session_id=ID,
        time_step_minutes=const(10),
    )
    summary = obj(
        scenario_id=ID, incident_id=ID, data_origin=S, forecast_issue_time_utc=T, has_fire=B, spatial=sp
    )
    event = obj(
        agent_id=maybe(ID),
        step_index=I,
        action_type=S,
        rows=arr(cell),
        cols=arr(cell),
        cells_modified=I,
        strength=N,
        timestamp_utc=T,
    )
    full = obj(
        **common,
        model_id=S,
        mode=S,
        status=status,
        weather_mode=const("issue_persistence"),
        created_at_utc=T,
        updated_at_utc=T,
        wall_clock_elapsed_s=N,
        playback_speed=N,
        current_step=I,
        max_steps=I,
        simulation_time_min=N,
        simulation_timestamp_utc=T,
        seed=I,
        latest_seq=I,
        spatial=sp,
        state=state,
        interventions_applied=arr(event),
        resources=maybe(resources),
        error=Z,
    )
    metrics = obj(
        policy=S,
        contain_min=maybe(N),
        **{
            k: N
            for k in (
                "steps burned_km2 new_km2 contained escape asset_km2 water_l "
                "retardant_l line_m travel_km utilisation tasks completion refills refill_demand aborts violations unreachable "
                "fallbacks reroutes withdrawal_used budget_used planner_s total_s"
            ).split()
        },
    )
    pct = grid(maybe(dict(type="number", minimum=0, maximum=100)))
    score = obj(
        model_version=S,
        data_origin=S,
        target=S,
        center_lat_lon=arr(N, 2),
        radius_km=N,
        site=S,
        day=S,
        last_weather=S,
        recorded_start_probability=N,
        ignition_probability=Z,
        model_id=S,
    )
    score["properties"].update(
        geographic_transfer=B, outside_training_range=arr(S), applicability=S, uncertainty=S
    )
    frame = obj(
        event_id=S,
        event_type=const("fire.state_updated"),
        session_id=ID,
        seq=I,
        wall_clock_utc=T,
        simulation_time_min=N,
        simulation_timestamp_utc=T,
        playback_speed=N,
        data_origin=S,
        is_provisional=B,
        payload={
            "oneOf": [
                obj(update_mode=const("full"), snapshot=state),
                obj(update_mode=const("delta"), delta=delta),
            ]
        },
    )
    generated.update(
        Error=obj(
            error=obj(code=S, message=S, field=maybe(S), details=A),
            request_id=ID,
            timestamp_utc=T,
            contract_version=V,
        ),
        Health=obj(
            status=S,
            service=S,
            is_mock=B,
            contract_version=V,
            timestamp_utc=T,
            models_loaded=B,
            warnings=arr(S),
        ),
        Capabilities=obj(
            contract_version=V,
            api_prefix=S,
            is_mock=B,
            grid_height=I,
            grid_width=I,
            resolution_m=N,
            time_step_minutes=I,
            simulation_area_km2=N,
            canonical_crs=S,
            supported_forecast_horizons_h=arr(I),
            supported_interventions=obj(control_line=B, water=B, retardant=B, burnout=B),
            models=arr(
                obj(
                    model_id=S,
                    module=S,
                    version=S,
                    availability=S,
                    description=S,
                    supported_horizons_h=maybe(arr(I)),
                    limitations=arr(S),
                    is_provisional=B,
                )
            ),
            locked_holdout_note=S,
            release=S,
            sha256=S,
            configuration=c.Settings.model_json_schema(),
            policies=arr(S),
            device=const("cpu"),
        ),
        Summary=summary,
        Catalog=arr(summary),
        ForecastResult=react,
        Contain=contain,
        LegacyContain=legacy,
        PreventResult=obj(
            contract_version=V,
            scenario_id=ID,
            data_origin=const("model_generated"),
            model=const("within_grid_rank_v1"),
            model_availability=S,
            timestamp_utc=T,
            spatial=sp,
            relative_percentile=pct,
            valid_mask=grid(B),
            sensitivity_points=pct,
            factor_percentiles=maybe(
                obj(heat=pct, dry_day=pct, wind=pct, slope=pct, dryness=pct, fine_load=pct)
            ),
            risk_class=grid({"enum": list(range(6))}),
            risk_class_method=S,
            risk_class_counts=obj(invalid=I, low=I, moderate=I, high=I, very_high=I, extreme=I),
            valid_cell_count=I,
            mean_relative_percentile=N,
            max_relative_percentile=N,
            mean_sensitivity_points=N,
            ignition_probability=Z,
            ignition_probability_availability=const("unavailable"),
            ignition_probability_blocker=S,
            limitations=arr(S),
        ),
        ProxyResult=obj(
            model=S,
            model_version=S,
            data_origin=S,
            score=N,
            calibrated=B,
            is_ignition_probability=const(False),
            ignition_probability=Z,
            limitations=arr(S),
        ),
        RecordedResult=score,
        Snapshot=full,
        State=state,
        Delta=delta,
        Frame=frame,
        History=obj(
            **common,
            total_steps=I,
            points=arr(obj(**counts, active_front_cells=I, interventions_at_step=I, delta=maybe(delta))),
        ),
        Action=obj(
            contract_version=V,
            session_id=ID,
            action=S,
            previous_status=status,
            status=status,
            current_step=I,
            simulation_time_min=N,
            message=S,
            updated_at_utc=T,
        ),
        InterventionResult=obj(
            contract_version=V,
            session_id=ID,
            step_index=I,
            action_type=S,
            cells_requested=I,
            cells_modified=I,
            effective_strength=N,
            data_origin=S,
            message=S,
        ),
        Inventory=obj(
            config=maybe(resources),
            remaining_depot=obj(water=I, control_line=I, retardant=I),
            task_ticks_left=I,
            withdrawal_ticks_left=dict(type="object", additionalProperties=I),
            agents=arr(agent),
        ),
        Compare=obj(
            session_id=ID,
            scenario_id=ID,
            release=S,
            policy=S,
            physics=S,
            react_model=maybe(S),
            input_origin=S,
            data_origin=S,
            metrics=met,
            treated=metrics,
            baseline=metrics,
            disclaimer=S,
        ),
        Checkpoint=obj(checkpoint_id=ID, session_id=ID, step_index=I, status=status),
        Discard=obj(checkpoint_id=ID),
        Layers=obj(agents=fc, routes=fc, interventions=fc, treated=fc, baseline=fc),
        ForecastLayers=arr(fc),
        Timeline=arr(obj(step_index=I, agents=arr(agent), metrics=met)),
    )
    for k in ["Timeline", "Inventory"]:
        generated[k]["$defs"] = defs
    return generated


if __name__ == "__main__":
    import jsonschema

    DEST.mkdir(parents=True, exist_ok=True)
    for name, schema in schemas().items():
        schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": name, **schema}
        jsonschema.Draft202012Validator.check_schema(schema)
        (DEST / (name + ".json")).write_text(json.dumps(schema, indent=2), encoding="utf8")
    print("Generated", len(schemas()), "standalone schemas")
