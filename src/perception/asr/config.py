chatbot_config = {
    "URL": "http://localhost:5005/webhooks/rest/webhook",
    "DEBUG": True,  # When this flag is set, the UI displays detailed riva data
    "VERBOSE": True,  # print logs/details for diagnostics
}

riva_config = {
    "RIVA_SPEECH_API_URL": "localhost:50051",  # Replace the IP port with your hosted RIVA endpoint
    "VERBOSE": True,  # print logs/details for diagnostics
}


asr_config = {
    "VERBOSE": True,  # Print logs/details for diagnostics
    "SAMPLING_RATE": 16000,  # The Sampling Rate for the audio input file. The only value currently supported is 16000
    "LANGUAGE_CODE": "fr-FR",  # The language code as a BCP-47 language tag. The only value currently supported is "en-US"
    "SHOW_INTERIM": True,
    # Disable punctuation to remove the BERT PnC model round-trip from every final.
    # Re-enable if punctuation is needed downstream; expect +100–300 ms per utterance.
    "ENABLE_AUTOMATIC_PUNCTUATION": True,
    "VERBATIM_TRANSCRIPTS": True,
    "PROFANITY_FILTER": False,
    "SPEAKER_DIARIZATION": True,
    "DIARIZATION_MAX_SPEAKERS": 3,
    "CONFIDENCE_THRESHOLD": -0.5,  # logit threshold for filtering ASR results (higher = more confident only)

    # ── Endpointing tuning (client-side, no model rebuild required) ───────────
    # Source: https://docs.nvidia.com/deeplearning/riva/user-guide/docs/reference/protos/protos.html
    # and     https://docs.nvidia.com/deeplearning/riva/user-guide/docs/asr/asr-pipeline-configuration.html
    #
    # stop_history   – window (ms) of silence required to declare end-of-utterance.
    #                  Server default: 800 ms. Lowering this is the single biggest
    #                  lever for faster finals.
    # stop_threshold – fraction of blank AM frames in stop_history needed to
    #                  trigger EOU. Default: 0.98.
    # stop_history_eou   – 2-pass EOU: a first-pass partial with stability=1.0 is
    #                      emitted after this many ms of silence (must be < stop_history).
    #                      Gives a "near-final" result before the true final arrives.
    # stop_threshold_eou – blank-frame fraction for the 2-pass first pass.
    # start_history  – window (ms) used to detect start-of-utterance. Default: 300 ms.
    # start_threshold – non-blank fraction to detect speech onset. Default: 0.2.
    "ENDPOINTING": {
        "stop_history": 400,        # ms  (default 800) — saves ~400 ms per utterance
        "stop_threshold": 0.98,     # keep conservative
        "stop_history_eou": 160,    # ms  < stop_history; triggers 2-pass early stable partial
        "stop_threshold_eou": 0.6,
        "start_history": 200,       # ms  (default 300)
        "start_threshold": 0.1,
    },
}
