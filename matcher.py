import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
SKILLS=["python","java","c++","sql","mysql","postgresql","flask","django","fastapi","spring boot",
"rest api","docker","kubernetes","aws","azure","git","github actions","jenkins","linux","terraform",
"prometheus","grafana","machine learning","nlp","pandas","numpy","scikit-learn","react","javascript",
"html","css","data structures","algorithms","redis","mongodb","pytest","ci/cd","microservices"]
ROLES={"Python Backend Developer":["python","flask","django","fastapi","sql","rest api"],
"Java Backend Developer":["java","spring boot","sql","rest api","microservices"],
"DevOps / Cloud Engineer":["linux","docker","kubernetes","aws","jenkins","terraform","ci/cd"],
"Data Analyst":["python","sql","pandas","numpy"],
"Machine Learning Engineer":["python","machine learning","scikit-learn","pandas","numpy"],
"Frontend Developer":["javascript","react","html","css"]}
def find_skills(text):
 t=re.sub(r"\s+"," ",text.lower())
 return [s for s in SKILLS if re.search(r"(?<![a-z0-9+#])"+re.escape(s)+r"(?![a-z0-9+#])",t)]
def analyze_match(resume,job):
 rs=find_skills(resume); js=find_skills(job); matched=[s for s in js if s in rs]; missing=[s for s in js if s not in rs]
 coverage=len(matched)/len(js)*100 if js else 0
 try:
  m=TfidfVectorizer(stop_words="english",ngram_range=(1,2)).fit_transform([resume,job])
  similarity=float(cosine_similarity(m[0:1],m[1:2])[0][0]*100)
 except ValueError:similarity=0
 roles=[]
 for role,req in ROLES.items():
  found=sorted(set(rs)&set(req))
  if found:roles.append({"role":role,"match_percent":round(len(found)/len(req)*100,2),"matched_skills":found})
 roles.sort(key=lambda x:x["match_percent"],reverse=True)
 return {"score":round(.8*coverage+.2*similarity,2),"skill_coverage_percent":round(coverage,2),
 "text_similarity_percent":round(similarity,2),"resume_skills":rs,"job_required_skills":js,
 "matched_skills":matched,"missing_skills":missing,"recommended_roles":roles[:5],
 "scoring_explanation":"80% explicit job-skill coverage + 20% TF-IDF cosine similarity"}
