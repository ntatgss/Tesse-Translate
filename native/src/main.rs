//! One local recording per invocation. Input is 16 kHz mono PCM16-LE.
use std::io::{self, Read};
use tinyasr::{DEFAULT_BEAM, Files, Models, Transcription};

const VAD: &[u8] = include_bytes!("../../build/voice-data/silero_vad.onnx");

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut lang = std::env::args().nth(1).ok_or("missing language")?;
    let mut input = Vec::new();
    const LIMIT: u64 = 60 * 16000 * 2;
    io::stdin().take(LIMIT + 1).read_to_end(&mut input)?;
    if input.is_empty() || input.len() as u64 > LIMIT || input.len() % 2 != 0 {
        return Err("invalid PCM length".into());
    }
    let pcm: Vec<f32> = input
        .chunks_exact(2)
        .map(|p| i16::from_le_bytes([p[0], p[1]]) as f32 / 32768.0)
        .collect();
    if lang == "auto" {
        let mut lid =
            tinyasr::lid::Model::from_bytes(include_bytes!("../../build/voice-data/tinylid.bin"))?;
        lid.set_vad(VAD)?;
        lid.set_threads(2);
        let Some((detected, _)) = lid.detect(&pcm, &["vi", "en", "zh", "es", "fr"]) else {
            return Ok(());
        };
        lang = detected;
    }
    let asr: &[u8] = match lang.as_str() {
        "en" => include_bytes!("../../build/voice-data/en-ru-uk.tzf"),
        "vi" => include_bytes!("../../build/voice-data/vi.tzf"),
        "zh" => include_bytes!("../../build/voice-data/zh.tzf"),
        "es" => include_bytes!("../../build/voice-data/en-es-it-pt.tzf"),
        "fr" => include_bytes!("../../build/voice-data/fr-de.tzf"),
        _ => return Err("unsupported language".into()),
    };
    let mut models = Models::load(Files { asr, vad: VAD })?;
    models.set_threads(2);
    let mut transcription = Transcription::new(&models, &lang, DEFAULT_BEAM)?;
    transcription.push(&pcm);
    transcription.finish();

    // The first line identifies the spoken language, the remainder is UTF-8 text.
    let mut text = String::new();
    for word in transcription.flatten() {
        if !word.join && !text.is_empty() {
            text.push(' ');
        }
        text.push_str(&word.text);
    }
    println!("{lang}\n{text}");
    Ok(())
}
