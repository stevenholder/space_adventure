# VIS-02A • External observer. Run with the pinned Godot .NET editor from repo root.
# Build/import the client first. Use an isolated local guest server on 18291.
# "$GODOT" --path client/godot --script "$PWD/tools/vis_baseline.gd" -- \
#   -play -serverUrl ws://127.0.0.1:18291/ws -visOut /absolute/new/directory
# F6 saves a numbered frame and camera record. F7 times one 60 s traversal.
# Warm up first, return to the start and repeat. Keep the world-ready seed log.
extends SceneTree

const SAMPLE_US := 60000000
var folder := ""
var start := 0
var previous := 0
var frames: Array[float] = []
var observations := []
var shot := 0
var run := 0
var held6 := false
var held7 := false
var saving := false

func _initialize() -> void:
    var args := OS.get_cmdline_user_args()
    var idx := args.find("-visOut")
    if idx < 0 or idx + 1 >= args.size():
        push_error("Supply -visOut with a new absolute output directory")
        quit(2)
        return
    folder = args[idx + 1]
    if not folder.is_absolute_path() or DirAccess.dir_exists_absolute(folder) or DirAccess.make_dir_recursive_absolute(folder) != OK:
        push_error("Choose a new writable absolute directory")
        quit(2)
        return
    call_deferred("_boot")

func _boot() -> void:
    if change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene")) != OK:
        push_error("Cannot load the project main scene")
        quit(2)

func _data(cam: Camera3D) -> Dictionary:
    var sun := root.find_child("Sun", true, false) as DirectionalLight3D
    var result := {
        "position": str(cam.global_position), "basis": str(cam.global_basis),
        "fov_deg": cam.fov, "viewport": str(root.size), "max_fps": Engine.max_fps,
        "vsync": DisplayServer.window_get_vsync_mode(), "engine": Engine.get_version_info().string,
        "gpu": RenderingServer.get_video_adapter_name(), "cpu": OS.get_processor_name(),
        "draw_calls": Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
        "primitives": Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
        "static_bytes": Performance.get_monitor(Performance.MEMORY_STATIC),
        "video_bytes": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)
    }
    if sun != null:
        result["sun_direction_to_light"] = str(sun.global_basis.z)
        result["local_sun_dot"] = cam.global_position.normalized().dot(sun.global_basis.z)
    return result

func _save(name: String, data: Dictionary) -> void:
    var file := FileAccess.open(folder.path_join(name + ".json"), FileAccess.WRITE)
    if file == null:
        push_error("Cannot write " + name)
        return
    file.store_string(JSON.stringify(data, "  "))
    file.flush()
    if file.get_error() != OK:
        push_error("Write failed for " + name)
        return
    print("VIS saved ", name)

func _capture() -> void:
    saving = true
    await RenderingServer.frame_post_draw
    var cam := root.get_camera_3d()
    if cam != null:
        shot += 1
        var name := "view-%02d" % shot
        var img := root.get_texture().get_image()
        if img != null and not img.is_empty() and img.save_png(folder.path_join(name + ".png")) == OK:
            _save(name, _data(cam))
        else:
            push_error("Frame unavailable, use a windowed display")
    saving = false

func _summary(samples: Array[float]) -> Dictionary:
    var ordered := samples.duplicate()
    ordered.sort()
    var n := ordered.size()
    var mid := floori(n * 0.5)
    return {"count": n, "median_ms": (ordered[mid] + ordered[n - 1 - mid]) / 2.0,
        "p95_ms": ordered[ceili(n * 0.95) - 1]}

func _process(_delta: float) -> bool:
    if current_scene == null:
        return false
    var cam := root.get_camera_3d()
    var key6 := Input.is_key_pressed(KEY_F6)
    var key7 := Input.is_key_pressed(KEY_F7)
    var snap := key6 and not held6
    var record := key7 and not held7
    held6 = key6
    held7 = key7
    if cam == null or cam.name != "Eye":
        if start != 0:
            push_warning("VIS discarded run after losing the gameplay camera")
            start = 0
        return false
    if start == 0:
        if saving:
            return false
        if snap:
            _capture()
        elif record:
            run += 1
            frames.clear()
            observations = [_data(cam)]
            print("VIS starting 60 s route ", run)
            start = Time.get_ticks_usec()
            previous = start
        return false
    var now := Time.get_ticks_usec()
    frames.append((now - previous) / 1000.0)
    previous = now
    var elapsed := now - start
    if elapsed >= observations.size() * 1000000:
        var info := _data(cam)
        info["elapsed_s"] = elapsed / 1000000.0
        observations.append(info)
    if elapsed >= SAMPLE_US:
        var result := _summary(frames)
        result["elapsed_s"] = elapsed / 1000000.0
        result["observations"] = observations
        result["frame_intervals_ms"] = frames
        start = 0
        _save("route-%02d" % run, result)
    return false
