//! deflutter._native: PyO3 bindings of deflutter-core. The kernels run with the GIL released.

use deflutter_core as core;
use half::f16;
use numpy::{IntoPyArray, PyArray1, PyReadonlyArray1, PyReadonlyArray2, PyReadwriteArray2};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pyfunction]
#[pyo3(signature = (db, f_lo, df, center, search_pct, step_pct, min_conf_db, stick_db, relock_db, seed=None))]
#[allow(clippy::too_many_arguments)]
fn track<'py>(
    py: Python<'py>,
    db: PyReadonlyArray2<'py, f16>,
    f_lo: f64,
    df: f64,
    center: f64,
    search_pct: f64,
    step_pct: f64,
    min_conf_db: f64,
    stick_db: f64,
    relock_db: f64,
    seed: Option<usize>,
) -> (Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>) {
    let db = db.as_array();
    let (f_obs, conf) =
        py.detach(|| core::track(db, f_lo, df, center, search_pct, step_pct, min_conf_db, stick_db, relock_db, seed));
    (f_obs.into_pyarray(py), conf.into_pyarray(py))
}

/// See deflutter_core::correct_region. `progress(fraction)` is called after every block; an exception
/// it raises (e.g. a cancellation) stops the render and propagates.
#[pyfunction]
#[pyo3(signature = (x, start, r, keep, win, hop, rise, out, out_start, progress=None))]
#[allow(clippy::too_many_arguments)]
fn correct_region(
    py: Python<'_>,
    x: PyReadonlyArray2<'_, f32>,
    start: i64,
    r: PyReadonlyArray1<'_, f64>,
    keep: PyReadonlyArray1<'_, f64>,
    win: PyReadonlyArray1<'_, f64>,
    hop: usize,
    rise: f64,
    mut out: PyReadwriteArray2<'_, f32>,
    out_start: i64,
    progress: Option<Py<PyAny>>,
) -> PyResult<()> {
    let (x, r, keep, win) = (x.as_array(), r.as_slice()?, keep.as_slice()?, win.as_slice()?);
    let out = out.as_array_mut();
    let mut err = None;
    py.detach(|| {
        core::correct_region(x, start, r, keep, win, hop, rise, out, out_start, &mut |f| match &progress {
            None => true,
            Some(cb) => Python::attach(|py| cb.call1(py, (f,)).map_err(|e| err = Some(e)).is_ok()),
        })
    });
    err.map_or(Ok(()), Err)
}

/// See deflutter_core::varispeed. `x` and `out` are [frames, channels], C-contiguous, with as many
/// channels as each other. `progress` as in correct_region.
#[pyfunction]
#[pyo3(signature = (x, start, knots, ratio, out, progress=None))]
fn varispeed(
    py: Python<'_>,
    x: PyReadonlyArray2<'_, f32>,
    start: i64,
    knots: PyReadonlyArray1<'_, f64>,
    ratio: PyReadonlyArray1<'_, f64>,
    mut out: PyReadwriteArray2<'_, f32>,
    progress: Option<Py<PyAny>>,
) -> PyResult<()> {
    let ch = x.as_array().ncols();
    let (x, knots, ratio) = (x.as_slice()?, knots.as_slice()?, ratio.as_slice()?);
    if out.as_array().ncols() != ch || knots.len() != ratio.len() || knots.len() < 2 {
        return Err(PyValueError::new_err("varispeed: x and out need the same channels, knots and ratio the same length (>= 2)"));
    }
    if ratio.iter().any(|&r| r.is_nan() || r <= 0.0) || knots.windows(2).any(|k| k[1].is_nan() || k[1] <= k[0]) {
        return Err(PyValueError::new_err("varispeed: ratios must be positive and knots increasing"));
    }
    let out = out.as_slice_mut()?;
    let mut err = None;
    py.detach(|| {
        core::varispeed(x, ch, start, knots, ratio, out, &mut |f| match &progress {
            None => true,
            Some(cb) => Python::attach(|py| cb.call1(py, (f,)).map_err(|e| err = Some(e)).is_ok()),
        })
    });
    err.map_or(Ok(()), Err)
}

#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(track, m)?)?;
    m.add_function(wrap_pyfunction!(correct_region, m)?)?;
    m.add_function(wrap_pyfunction!(varispeed, m)?)?;
    Ok(())
}
