use std::path::PathBuf;
use std::process::Command;
use tauri::Manager;

fn resolve_python_core_dir(app: Option<&tauri::AppHandle>) -> PathBuf {
    if let Some(handle) = app {
        if let Ok(res_dir) = handle.path().resource_dir() {
            let cand = res_dir.join("python-core");
            if cand.is_dir() {
                return cand;
            }
        }
    }
    if let Ok(exe) = std::env::current_exe() {
        let mut cur = exe.parent().map(|p| p.to_path_buf());
        while let Some(d) = cur {
            let cand = d.join("python-core");
            if cand.is_dir() {
                return cand;
            }
            cur = d.parent().map(|p| p.to_path_buf());
        }
    }
    if let Some(manifest) = option_env!("CARGO_MANIFEST_DIR") {
        let mut p = PathBuf::from(manifest);
        p.pop();
        let cand = p.join("python-core");
        if cand.is_dir() {
            return cand;
        }
    }
    let mut dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    if dir.ends_with("src-tauri") {
        dir.pop();
    }
    dir.join("python-core")
}

fn resolve_data_dir(app: Option<&tauri::AppHandle>) -> Option<PathBuf> {
    if let Some(handle) = app {
        if let Ok(d) = handle.path().app_local_data_dir() {
            return Some(d);
        }
    }
    None
}

fn resolve_python_bin(core_dir: &PathBuf, data_dir: Option<&PathBuf>) -> String {
    if cfg!(target_os = "windows") {
        if let Some(dd) = data_dir {
            let dd_py = dd.join("venv").join("Scripts").join("python.exe");
            if dd_py.exists() {
                return dd_py.to_string_lossy().to_string();
            }
        }
        let win_py = core_dir.join(".venv").join("Scripts").join("python.exe");
        if win_py.exists() {
            return win_py.to_string_lossy().to_string();
        }
        return "python".to_string();
    }
    if let Some(dd) = data_dir {
        let dd_py = dd.join("venv/bin/python");
        if dd_py.exists() {
            return dd_py.to_string_lossy().to_string();
        }
    }
    let venv_py = core_dir.join(".venv/bin/python");
    if venv_py.exists() {
        return venv_py.to_string_lossy().to_string();
    }
    "python3".to_string()
}

fn validate_planet(p: &str) -> Result<(), String> {
    const ALLOWED: &[&str] = &[
        "earth", "moon", "mars", "mercury", "venus", "ceres", "vesta",
        "europa", "ganymede", "io", "titan",
        "sun", "jupiter", "saturn", "uranus", "neptune",
    ];
    if ALLOWED.contains(&p) { Ok(()) } else { Err(format!("Unsupported planet: {}", p)) }
}

fn validate_coords(lat: f64, lon: f64) -> Result<(), String> {
    if !lat.is_finite() || !lon.is_finite() || !(-90.0..=90.0).contains(&lat) || !(-180.0..=180.0).contains(&lon) {
        return Err("Invalid coordinates".to_string());
    }
    Ok(())
}

fn run_py_script_with_app(app: Option<&tauri::AppHandle>, args: Vec<String>) -> Result<String, String> {
    let core_dir = resolve_python_core_dir(app);
    let data_dir = resolve_data_dir(app);
    let py = resolve_python_bin(&core_dir, data_dir.as_ref());
    let mut cmd = Command::new(&py);
    cmd.args(&args).current_dir(&core_dir);
    if let Some(dd) = &data_dir {
        let _ = std::fs::create_dir_all(dd);
        cmd.env("CHAKRASAT_DATA_DIR", dd);
    }
    let output = cmd
        .output()
        .map_err(|e| format!("Failed to invoke python ({}): {}", py, e))?;

    if output.status.success() {
        Ok(String::from_utf8_lossy(&output.stdout).to_string())
    } else {
        let err = String::from_utf8_lossy(&output.stderr).to_string();
        Err(if err.is_empty() {
            format!("Python exited with status {}", output.status)
        } else {
            err
        })
    }
}

#[tauri::command]
async fn run_map_rag(
    app: tauri::AppHandle,
    lat: f64,
    lon: f64,
    planet: String,
    query: String,
    mode: String,
    ingest_only: Option<bool>,
) -> Result<String, String> {
    validate_planet(&planet)?;
    validate_coords(lat, lon)?;
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec![
            "map_rag.py".to_string(),
            "--lat".to_string(),
            lat.to_string(),
            "--lon".to_string(),
            lon.to_string(),
            "--planet".to_string(),
            planet,
            "--query".to_string(),
            query,
            "--mode".to_string(),
            mode,
        ];
        if ingest_only.unwrap_or(false) {
            args.push("--ingest-only".to_string());
        }
        run_py_script_with_app(Some(&app), args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn fetch_live_tles(app: tauri::AppHandle, category: Option<String>) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["tle_fetcher.py".to_string()];
        if let Some(cat) = category {
            if !cat.is_empty() {
                args.push("--category".to_string());
                args.push(cat);
            }
        }
        run_py_script_with_app(Some(&app), args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn check_models_status(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec!["model_vault.py".to_string(), "--action".to_string(), "status".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn download_hf_model(app: tauri::AppHandle, model_key: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "model_vault.py".to_string(),
            "--action".to_string(),
            "download".to_string(),
            "--model".to_string(),
            model_key,
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn enhance_tile(app: tauri::AppHandle, lat: f64, lon: f64, zoom: f64, planet: String, scale: u8) -> Result<String, String> {
    validate_planet(&planet)?;
    validate_coords(lat, lon)?;
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "enhancer.py".to_string(),
            "--lat".to_string(),
            lat.to_string(),
            "--lon".to_string(),
            lon.to_string(),
            "--zoom".to_string(),
            zoom.to_string(),
            "--planet".to_string(),
            planet,
            "--scale".to_string(),
            scale.to_string(),
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn run_spectral_scan(app: tauri::AppHandle, lat: f64, lon: f64, zoom: f64, planet: String, mode: String) -> Result<String, String> {
    validate_planet(&planet)?;
    validate_coords(lat, lon)?;
    if !matches!(mode.as_str(), "vessels" | "flood" | "fire") {
        return Err("Invalid scan mode".to_string());
    }
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "spectral_scanner.py".to_string(),
            "--lat".to_string(),
            lat.to_string(),
            "--lon".to_string(),
            lon.to_string(),
            "--zoom".to_string(),
            zoom.to_string(),
            "--planet".to_string(),
            planet,
            "--mode".to_string(),
            mode,
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn run_ml_discovery(app: tauri::AppHandle, lat: f64, lon: f64, zoom: f64, planet: String) -> Result<String, String> {
    validate_planet(&planet)?;
    validate_coords(lat, lon)?;
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "ml_discovery.py".to_string(),
            "--lat".to_string(),
            lat.to_string(),
            "--lon".to_string(),
            lon.to_string(),
            "--zoom".to_string(),
            zoom.to_string(),
            "--planet".to_string(),
            planet,
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn check_llama_status(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec!["llama_manager.py".to_string(), "--action".to_string(), "status".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn get_system_profile() -> Result<String, String> {
    let cores = std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(4);
    Ok(serde_json::json!({
        "os": std::env::consts::OS,
        "arch": std::env::consts::ARCH,
        "cpu_cores": cores,
    })
    .to_string())
}

#[tauri::command]
async fn check_environment(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(
            Some(&app),
            vec!["setup_env.py".to_string(), "--action".to_string(), "status".to_string()],
        )
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn bootstrap_python_env(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(
            Some(&app),
            vec!["setup_env.py".to_string(), "--action".to_string(), "bootstrap".to_string()],
        )
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn start_llama_server(
    app: tauri::AppHandle,
    model_path: Option<String>,
    ctx_size: Option<u32>,
    threads: Option<u32>,
    gpu_layers: Option<i32>,
) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["llama_manager.py".to_string(), "--action".to_string(), "start".to_string()];
        if let Some(m) = model_path {
            if !m.is_empty() {
                args.push("--model".to_string());
                args.push(m);
            }
        }
        if let Some(c) = ctx_size {
            args.push("--ctx-size".to_string());
            args.push(c.to_string());
        }
        if let Some(t) = threads {
            args.push("--threads".to_string());
            args.push(t.to_string());
        }
        if let Some(ngl) = gpu_layers {
            args.push("--gpu-layers".to_string());
            args.push(ngl.to_string());
        }
        run_py_script_with_app(Some(&app), args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn stop_llama_server(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec!["llama_manager.py".to_string(), "--action".to_string(), "stop".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn fetch_live_feed(
    app: tauri::AppHandle,
    feed: String,
    lat: Option<f64>,
    lon: Option<f64>,
    extra: Option<String>,
) -> Result<String, String> {
    if !matches!(
        feed.as_str(),
        "planes" | "earthquakes" | "aurora" | "eonet" | "asteroids" | "pin_env" | "geocode" | "horizons"
    ) {
        return Err(format!("Unsupported feed: {}", feed));
    }
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["live_feeds.py".to_string(), "--feed".to_string(), feed];
        if let Some(la) = lat {
            args.push("--lat".to_string());
            args.push(la.to_string());
        }
        if let Some(lo) = lon {
            args.push("--lon".to_string());
            args.push(lo.to_string());
        }
        if let Some(ex) = extra {
            if !ex.is_empty() {
                args.push("--extra".to_string());
                args.push(ex);
            }
        }
        run_py_script_with_app(Some(&app), args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn save_bookmark(
    app: tauri::AppHandle,
    planet: String,
    lat: f64,
    lon: f64,
    zoom: f64,
    label: String,
    notes: Option<String>,
) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "spatial_store.py".to_string(),
            "--action".to_string(),
            "save".to_string(),
            "--planet".to_string(),
            planet,
            "--lat".to_string(),
            lat.to_string(),
            "--lon".to_string(),
            lon.to_string(),
            "--zoom".to_string(),
            zoom.to_string(),
            "--label".to_string(),
            label,
            "--notes".to_string(),
            notes.unwrap_or_default(),
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn list_bookmarks(app: tauri::AppHandle) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec!["spatial_store.py".to_string(), "--action".to_string(), "list".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn delete_bookmark(app: tauri::AppHandle, id: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script_with_app(Some(&app), vec![
            "spatial_store.py".to_string(),
            "--action".to_string(),
            "delete".to_string(),
            "--id".to_string(),
            id,
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            if let Some(win) = app.get_webview_window("main") {
                let _ = win.set_icon(tauri::include_image!("icons/128x128@2x.png"));
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            get_system_profile,
            check_environment,
            bootstrap_python_env,
            run_map_rag,
            fetch_live_tles,
            check_models_status,
            download_hf_model,
            enhance_tile,
            run_spectral_scan,
            run_ml_discovery,
            check_llama_status,
            start_llama_server,
            stop_llama_server,
            fetch_live_feed,
            save_bookmark,
            list_bookmarks,
            delete_bookmark
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
