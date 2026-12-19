//! 为何切调用 Janri v1 的 C 接口（Python 用 ctypes 调）。
//!
//! Janri（https://github.com/GrandDuke1106/Janri ，MIT）的 46 个动作和 Mortal 的编号完全相同，
//! 所以这里只做一件事：按局重放 mjai 事件，在指定的时点编码局面、跑一次网络，返回各合法动作的
//! log 概率（不合法的给 null）。重放逻辑照抄 janri-cli 的 `LiveMjaiSession`（去掉 v2 和对局用的部分）。
//!
//! 接口：
//! - `nj_load(path) -> *Engine`，失败返回空指针，原因用 `nj_last_error()` 取
//! - `nj_eval(engine, request_json) -> *char`：请求 `{"ruleset": "majsoul", "games": [{"seat": 0, "events": [...], "points": [i, ...]}]}`，
//!   point i 表示“处理完 events[0..=i] 之后，seat 要做的选择”。返回 `{"rows": [[每个 game 的每个 point：46 个数或 null] 或 null]}`，
//!   该时点轮不到 seat 做选择时整行是 null。失败返回空指针。
//! - `nj_free_string`、`nj_free`
use std::cell::RefCell;
use std::ffi::{CStr, CString, c_char};
use std::panic::{AssertUnwindSafe, catch_unwind};

use anyhow::{Context, Result, anyhow, bail};
use janri_core::{DecisionPhase, KyokuState, LegalActionMask, MjaiEvent, RulesetConfig, SeatGameHistory};
use janri_nn::{InferenceEngine, InferenceGatingConfig, ModelGeneration};
use janri_obs::PublicObs;
use rayon::prelude::*;
use serde_json::{Value, json};

thread_local! {
    static LAST_ERROR: RefCell<CString> = RefCell::new(CString::default());
}

fn set_error(e: impl std::fmt::Display) {
    let s = CString::new(e.to_string().replace('\0', " ")).unwrap_or_default();
    LAST_ERROR.with(|c| *c.borrow_mut() = s);
}

pub struct Engine {
    inner: InferenceEngine,
}

fn ruleset(name: &str) -> Result<RulesetConfig> {
    Ok(match name {
        "tenhou" | "tenhou-hanchan" => RulesetConfig::tenhou_hanchan(),
        "tenhou-tonpu" => RulesetConfig::tenhou_tonpu(),
        "majsoul" | "mahjong-soul" | "" => RulesetConfig::mahjong_soul_hanchan(),
        "majsoul-tournament" => RulesetConfig::mahjong_soul_tournament(),
        "m-league" => RulesetConfig::m_league(),
        _ => bail!("unknown ruleset {name}"),
    })
}

/// 一局的重放状态（单个视角）
struct Replay {
    hero: u8,
    rules: RulesetConfig,
    tracked: [i32; 4],
    history: [SeatGameHistory; 4],
    ks: Option<KyokuState>,
}

impl Replay {
    fn new(hero: u8, rules: RulesetConfig) -> Self {
        Self { hero, rules, tracked: [rules.start_score; 4], history: [SeatGameHistory::default(); 4], ks: None }
    }

    fn ingest(&mut self, ev: &MjaiEvent) -> Result<()> {
        match ev {
            MjaiEvent::StartGame { .. } => {
                self.tracked = [self.rules.start_score; 4];
                self.history = [SeatGameHistory::default(); 4];
                self.ks = None;
            }
            MjaiEvent::StartKyoku { bakaze, kyoku, honba, kyotaku, oya, dora_marker, scores, tehais } => {
                if let Some(prev) = self.ks.as_mut() {
                    prev.record_completed_into_history(&mut self.history);
                }
                let mut ks = KyokuState::from_start_kyoku_mjai(
                    self.rules, bakaze, *kyoku, *honba, *kyotaku, *oya, dora_marker, *scores, self.tracked, tehais,
                )?;
                ks.table_history = self.history;
                self.tracked = ks.scores;
                self.ks = Some(ks);
            }
            MjaiEvent::ReachAccepted { scores, deltas, .. }
            | MjaiEvent::Hora { scores, deltas, .. }
            | MjaiEvent::Ryukyoku { scores, deltas, .. } => {
                if let Some(ks) = self.ks.as_mut() {
                    ks.apply_live_mjai_event(ev)?;
                    self.tracked = ks.scores;
                } else if let Some(sc) = scores {
                    self.tracked = *sc;
                } else if let Some(d) = deltas {
                    for (dst, &dv) in self.tracked.iter_mut().zip(d.iter()) {
                        *dst += dv;
                    }
                }
            }
            MjaiEvent::EndKyoku => {
                if let Some(ks) = self.ks.as_mut() {
                    ks.apply_live_mjai_event(ev)?;
                    self.tracked = ks.scores;
                    ks.record_completed_into_history(&mut self.history);
                }
            }
            MjaiEvent::EndGame => {
                self.ks = None;
            }
            _ => {
                if let Some(ks) = self.ks.as_mut() {
                    ks.apply_live_mjai_event(ev)?;
                    self.tracked = ks.scores;
                }
            }
        }
        Ok(())
    }

    /// 这一刻轮到 hero 做选择的话，返回局面编码和合法动作
    fn decision(&self) -> Option<(PublicObs, LegalActionMask)> {
        let ks = self.ks.as_ref()?;
        let hero = self.hero;
        let me = &ks.players[hero as usize];
        if me.unknown_tiles > 0 {
            return None;
        }
        let mine = match ks.phase {
            DecisionPhase::SelfTurn { actor } => actor == hero && me.hand.total_tiles() % 3 == 2,
            DecisionPhase::ReachDiscard { actor } | DecisionPhase::MeldDiscard { actor } | DecisionPhase::KanSelect { actor } => {
                actor == hero
            }
            DecisionPhase::Claim { discarder, .. } => discarder != hero && ks.claim_responses[hero as usize].is_none(),
            _ => false,
        };
        if !mine {
            return None;
        }
        let legal = ks.legal_actions(hero);
        if legal.is_empty() {
            return None;
        }
        Some((PublicObs::encode(ks, hero), legal))
    }
}

struct Game {
    seat: u8,
    events: Vec<MjaiEvent>,
    points: Vec<usize>,
}

fn parse_request(text: &str) -> Result<(RulesetConfig, Vec<Game>)> {
    let v: Value = serde_json::from_str(text).context("request is not JSON")?;
    let rules = ruleset(v.get("ruleset").and_then(Value::as_str).unwrap_or(""))?;
    let mut games = Vec::new();
    for (gi, g) in v.get("games").and_then(Value::as_array).ok_or_else(|| anyhow!("missing games"))?.iter().enumerate() {
        let seat = g.get("seat").and_then(Value::as_u64).filter(|&s| s < 4).ok_or_else(|| anyhow!("game {gi}: bad seat"))? as u8;
        let mut events = Vec::new();
        for (i, e) in g.get("events").and_then(Value::as_array).ok_or_else(|| anyhow!("game {gi}: missing events"))?.iter().enumerate() {
            events.push(serde_json::from_value(e.clone()).with_context(|| format!("game {gi}: event {i} not understood: {e}"))?);
        }
        let mut points = Vec::new();
        for p in g.get("points").and_then(Value::as_array).ok_or_else(|| anyhow!("game {gi}: missing points"))? {
            let p = p.as_u64().ok_or_else(|| anyhow!("game {gi}: bad point"))? as usize;
            if p >= events.len() {
                bail!("game {gi}: point {p} out of range");
            }
            points.push(p);
        }
        games.push(Game { seat, events, points });
    }
    Ok((rules, games))
}

/// 重放一局，取各时点的局面
fn collect(rules: RulesetConfig, g: &Game) -> Result<Vec<Option<(PublicObs, LegalActionMask)>>> {
    let mut order: Vec<usize> = (0..g.points.len()).collect();
    order.sort_by_key(|&k| g.points[k]);
    let mut out: Vec<Option<(PublicObs, LegalActionMask)>> = (0..g.points.len()).map(|_| None).collect();
    let mut r = Replay::new(g.seat, rules);
    let mut next = 0usize;
    for k in order {
        let p = g.points[k];
        while next <= p {
            r.ingest(&g.events[next]).with_context(|| format!("event {next}"))?;
            next += 1;
        }
        out[k] = r.decision();
    }
    Ok(out)
}

fn eval(engine: &Engine, text: &str) -> Result<String> {
    if engine.inner.generation() != ModelGeneration::V1 {
        bail!("only Janri v1 weights are supported");
    }
    let (rules, games) = parse_request(text)?;
    let states: Vec<Vec<Option<(PublicObs, LegalActionMask)>>> =
        games.par_iter().map(|g| collect(rules, g)).collect::<Result<_>>()?;
    let mut obs = Vec::new();
    let mut masks = Vec::new();
    for s in states.iter().flatten().flatten() {
        obs.push(s.0.clone());
        masks.push(s.1);
    }
    let weights = vec![rules.rank_weights; obs.len()];
    let gating = InferenceGatingConfig { deal_in_risk_penalty: 0.0, enable_all_last_minogashi_gate: false };
    let outs = if obs.is_empty() { Vec::new() } else { engine.inner.forward_batch(&obs, None, &masks, &weights, gating) };
    let mut it = outs.into_iter();
    let rows: Vec<Vec<Value>> = states
        .iter()
        .map(|g| {
            g.iter()
                .map(|s| match s {
                    None => Value::Null,
                    Some((_, mask)) => {
                        let o = it.next().expect("one output per state");
                        Value::Array(
                            (0..46)
                                .map(|a| {
                                    let v = o.masked_log_probs[a];
                                    if mask.0 >> a & 1 == 1 && v.is_finite() { json!(v) } else { Value::Null }
                                })
                                .collect(),
                        )
                    }
                })
                .collect()
        })
        .collect();
    Ok(json!({ "rows": rows }).to_string())
}

/// # Safety
/// `path` 必须是以 0 结尾的 UTF-8 字符串
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nj_load(path: *const c_char) -> *mut Engine {
    let r = catch_unwind(|| -> Result<Engine> {
        if path.is_null() {
            bail!("null path");
        }
        let p = unsafe { CStr::from_ptr(path) }.to_str().context("path is not UTF-8")?;
        let inner = InferenceEngine::load_safetensors(std::path::Path::new(p), false, false)?;
        if inner.generation() != ModelGeneration::V1 {
            bail!("only Janri v1 weights are supported");
        }
        Ok(Engine { inner })
    });
    match r {
        Ok(Ok(e)) => Box::into_raw(Box::new(e)),
        Ok(Err(e)) => {
            set_error(format!("{e:#}"));
            std::ptr::null_mut()
        }
        Err(_) => {
            set_error("panic while loading");
            std::ptr::null_mut()
        }
    }
}

/// # Safety
/// `engine` 来自 `nj_load`；`request` 是以 0 结尾的 UTF-8 字符串
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nj_eval(engine: *const Engine, request: *const c_char) -> *mut c_char {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<String> {
        if engine.is_null() || request.is_null() {
            bail!("null argument");
        }
        let e = unsafe { &*engine };
        let text = unsafe { CStr::from_ptr(request) }.to_str().context("request is not UTF-8")?;
        eval(e, text)
    }));
    match r {
        Ok(Ok(s)) => CString::new(s).map(CString::into_raw).unwrap_or(std::ptr::null_mut()),
        Ok(Err(e)) => {
            set_error(format!("{e:#}"));
            std::ptr::null_mut()
        }
        Err(_) => {
            set_error("panic while evaluating");
            std::ptr::null_mut()
        }
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn nj_last_error() -> *const c_char {
    LAST_ERROR.with(|c| c.borrow().as_ptr())
}

/// # Safety
/// `s` 来自 `nj_eval`
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nj_free_string(s: *mut c_char) {
    if !s.is_null() {
        drop(unsafe { CString::from_raw(s) });
    }
}

/// # Safety
/// `engine` 来自 `nj_load`
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nj_free(engine: *mut Engine) {
    if !engine.is_null() {
        drop(unsafe { Box::from_raw(engine) });
    }
}
