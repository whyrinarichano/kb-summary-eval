"""모듈1 ④ 사람 검수 도구 (로컬 서버 + HTML 2종).

  /boundary  요약 경계 검수: 왼쪽 PDF 뷰어, 오른쪽 분리 결과. 요약·본문 쪽 범위를 고쳐 저장
  /figures   표·그래프·이미지 표시: 쪽 이미지 위에 드래그로 상자를 그려 종류와 함께 저장

저장 위치(annotations_dir): boundary.json/csv, figures.json/csv.
split 은 boundary.json 을 덮어쓰기 규칙으로, figures 명령은 figures.json 을 해석 입력으로 쓴다.
"""
