import os
import pytest


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('CBAR_INTEGRATION')!='1',reason='Requires populated local index')
def test_streamlit_query_tabs_and_navigation():
    from streamlit.testing.v1 import AppTest
    from src.config import ROOT
    at=AppTest.from_file(ROOT/'app.py',default_timeout=60).run()
    assert not at.exception
    assert [checkbox.label for checkbox in at.checkbox]==['Loại chính file truy vấn']
    source=next(r for r in at.radio if r.label=='Nguồn truy vấn')
    assert source.options==['Tải âm thanh','Mẫu trong CSDL']
    source.set_value(source.options[1]).run()
    at.button[0].click().run(timeout=60)
    assert not at.exception
    assert not at.error
    assert len(at.tabs)==9
    assert len(at.metric)==5
    assert not any(caption.value.startswith('D = ') for caption in at.caption)
    ranking=next(frame.value for frame in at.dataframe if 'filename' in frame.value.columns)
    assert not {'comment','source_key','group_type'} & set(ranking.columns)
    assert not ranking.filename.str.startswith('v2/').any()
    assert not ranking.clip_id.str.startswith('v2_').any()
    assert all(filename==f'{instrument}/{clip_id}.wav' for filename,instrument,clip_id
               in zip(ranking.filename,ranking.instrument,ranking.clip_id))
    nav=next(r for r in at.radio if len(r.options)==4)
    nav.set_value(nav.options[2]).run()
    assert not at.exception
    assert 'Recall@5' in at.dataframe[0].value.columns
    assert any(table.value['K'].tolist()==[1,5,10,20,50,100,160]
               for table in at.dataframe if 'K' in table.value.columns)
    nav=next(r for r in at.radio if len(r.options)==4)
    nav.set_value(nav.options[3]).run()
    assert not at.exception
