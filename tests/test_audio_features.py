import io
import librosa
import numpy as np
import pytest
import soundfile as sf
from src.config import GROUP_DIMS,project_path
from src.preprocess import load_audio,prepare_samples
from src.extract_all import extract_all


def test_real_clip_features_match_independent_librosa_calls(cfg):
    audio=load_audio(project_path('data/audio/violin/violin_001.wav'),cfg,strict_duration=True)
    got=extract_all(audio,cfg); y,sr=audio.samples,audio.sample_rate
    args={'n_fft':2048,'hop_length':512,'window':'hann'}
    mfcc=librosa.feature.mfcc(y=y,sr=sr,n_mfcc=13,**args)
    chroma=librosa.feature.chroma_stft(y=y,sr=sr,**args)
    cent=librosa.feature.spectral_centroid(y=y,sr=sr,**args)
    bw=librosa.feature.spectral_bandwidth(y=y,sr=sr,**args)
    roll=librosa.feature.spectral_rolloff(y=y,sr=sr,roll_percent=.85,**args)
    contrast=librosa.feature.spectral_contrast(y=y,sr=sr,n_bands=6,quantile=.02,**args)
    zcr=librosa.feature.zero_crossing_rate(y,frame_length=2048,hop_length=512)
    rms=librosa.feature.rms(y=y,frame_length=2048,hop_length=512)
    expected={'timbre':np.r_[mfcc.mean(axis=1),mfcc.std(axis=1)],'pitch':chroma.mean(axis=1),
        'spectral':np.r_[cent.mean(),cent.std(),bw.mean(),bw.std(),roll.mean(),roll.std(),contrast.mean(axis=1)],
        'energy':np.r_[zcr.mean(),zcr.std(),rms.mean(),rms.std()]}
    for g,d in GROUP_DIMS.items():
        assert got.vectors[g].shape==(d,)
        assert got.vectors[g].dtype==np.float32
        np.testing.assert_allclose(got.vectors[g],expected[g],rtol=2e-5,atol=1e-5)


def test_stereo_resampling_and_hash(cfg):
    sr=44100; t=np.arange(sr*2)/sr; wave=.2*np.sin(2*np.pi*440*t)+.03
    stereo=np.column_stack([wave,wave]); audio=prepare_samples(stereo,sr,cfg)
    assert len(audio.samples)==44100
    assert abs(audio.samples.mean())<1e-6
    assert audio.sha256==prepare_samples(stereo,sr,cfg).sha256
    assert audio.samples.dtype==np.float32


@pytest.mark.parametrize('seconds',[0.3,61])
def test_invalid_query_duration(cfg,seconds):
    with pytest.raises(ValueError,match='khoảng cho phép'):
        prepare_samples(np.ones(int(seconds*22050)),22050,cfg)


def test_dataset_duration_is_not_padded(cfg):
    with pytest.raises(ValueError,match='khoảng cho phép'):
        prepare_samples(np.ones(6*22050),22050,cfg,strict_duration=True)


@pytest.mark.parametrize('value',[0,np.nan,np.inf])
def test_silent_and_nonfinite_audio_rejected(cfg,value):
    with pytest.raises(ValueError): prepare_samples(np.full(22050*2,value),22050,cfg)


def test_bytes_and_path_preprocess_identical(cfg):
    path=project_path('data/audio/violin/violin_001.wav')
    a=load_audio(path,cfg); b=load_audio(path.read_bytes(),cfg)
    assert a.sha256==b.sha256
    np.testing.assert_array_equal(a.samples,b.samples)


def test_corrupt_media_has_actionable_error(cfg):
    with pytest.raises(ValueError,match='WAV, MP3, FLAC'):
        load_audio(b'not an audio file',cfg)
