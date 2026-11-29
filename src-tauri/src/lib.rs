use std::path::PathBuf;
use std::process::Command;

fn resolve_python_core_dir() -> PathBuf {
    let mut dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    if dir.ends_with("src-tauri") {
        dir.pop();
    }
    dir.join("python-core")
}

fn resolve_python_bin(core_dir: &PathBuf) -> String {
    let venv_py = core_dir.join(".venv/bin/python");
    if venv_py.exists() {
        return venv_py.to_string_lossy().to_string();
    }
    "python3".to_string()
}

fn run_py_script(args: Vec<String>) -> Result<String, String> {
    let core_dir = resolve_python_core_dir();
    let py = resolve_python_bin(&core_dir);
    let output = Command::new(&py)
        .args(&args)
        .current_dir(&core_dir)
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
async fn run_stac_scan(preset: String, collection: String, bbox: Option<String>) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec![
            "stac_fetcher.py".to_string(),
            "--collection".to_string(),
            collection,
        ];
        if let Some(b) = bbox {
            args.push("--bbox".to_string());
            args.push(b);
        } else {
            args.push("--preset".to_string());
            args.push(preset);
        }
        run_py_script(args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn run_magnav_sim(steps: u32) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec![
            "magnav_engine.py".to_string(),
            "--steps".to_string(),
            steps.to_string(),
        ])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn run_map_rag(
    lat: f64,
    lon: f64,
    planet: String,
    query: String,
    mode: String,
    ingest_only: Option<bool>,
) -> Result<String, String> {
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
        run_py_script(args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn fetch_live_tles() -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || run_py_script(vec!["tle_fetcher.py".to_string()]))
        .await
        .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn check_models_status() -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec!["model_vault.py".to_string(), "--action".to_string(), "status".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn download_hf_model(model_key: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec![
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
async fn enhance_tile(lat: f64, lon: f64, zoom: f64, planet: String, scale: u32) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec![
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
async fn run_spectral_scan(lat: f64, lon: f64, zoom: f64, planet: String, mode: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec![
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
async fn run_ml_discovery(lat: f64, lon: f64, zoom: f64, planet: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        run_py_script(vec![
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
async fn start_phone_bridge() -> Result<String, String> {
    let core_dir = resolve_python_core_dir();
    let py = resolve_python_bin(&core_dir);
    let test_out = Command::new(&py)
        .args(["phone_sensor_server.py", "--test"])
        .current_dir(&core_dir)
        .output()
        .map_err(|e| format!("Failed to get LAN IP: {}", e))?;

    let _ = Command::new(&py)
        .args(["phone_sensor_server.py", "--port", "8765"])
        .current_dir(&core_dir)
        .spawn();

    Ok(String::from_utf8_lossy(&test_out.stdout).to_string())
}

#[tauri::command]
async fn check_llama_status() -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(|| {
        run_py_script(vec!["llama_manager.py".to_string(), "--action".to_string(), "status".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn start_llama_server(model_path: Option<String>) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["llama_manager.py".to_string(), "--action".to_string(), "start".to_string()];
        if let Some(m) = model_path {
            if !m.is_empty() {
                args.push("--model".to_string());
                args.push(m);
            }
        }
        run_py_script(args)
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[tauri::command]
async fn stop_llama_server() -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(|| {
        run_py_script(vec!["llama_manager.py".to_string(), "--action".to_string(), "stop".to_string()])
    })
    .await
    .map_err(|e| format!("Task join error: {}", e))?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            run_stac_scan,
            run_magnav_sim,
            run_map_rag,
            fetch_live_tles,
            check_models_status,
            download_hf_model,
            enhance_tile,
            run_spectral_scan,
            run_ml_discovery,
            start_phone_bridge,
            check_llama_status,
            start_llama_server,
            stop_llama_server
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
