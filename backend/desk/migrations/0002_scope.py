from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("desk", "0001_initial")]
    operations = [
        migrations.RunSQL(
            "ALTER TABLE desk_issue ADD CONSTRAINT scoped_issue_parent FOREIGN KEY (app_id,parent_id) REFERENCES desk_issue(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_issue DROP CONSTRAINT scoped_issue_parent",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_issue ADD CONSTRAINT scoped_issue_duplicate FOREIGN KEY (app_id,duplicate_id) REFERENCES desk_issue(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_issue DROP CONSTRAINT scoped_issue_duplicate",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_issue ADD CONSTRAINT scoped_issue_assignee FOREIGN KEY (app_id,assignee_id) REFERENCES desk_appmembership(app_id,user_id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_issue DROP CONSTRAINT scoped_issue_assignee",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_issuelabel ADD CONSTRAINT scoped_issuelabel_issue FOREIGN KEY (app_id,issue_id) REFERENCES desk_issue(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_issuelabel DROP CONSTRAINT scoped_issuelabel_issue",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_issuelabel ADD CONSTRAINT scoped_issuelabel_label FOREIGN KEY (app_id,label_id) REFERENCES desk_label(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_issuelabel DROP CONSTRAINT scoped_issuelabel_label",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_relation ADD CONSTRAINT scoped_relation_issue FOREIGN KEY (app_id,issue_id) REFERENCES desk_issue(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_relation DROP CONSTRAINT scoped_relation_issue",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_relation ADD CONSTRAINT scoped_relation_target FOREIGN KEY (app_id,target_id) REFERENCES desk_issue(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_relation DROP CONSTRAINT scoped_relation_target",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_document ADD CONSTRAINT scoped_document_repository FOREIGN KEY (app_id,repository_id) REFERENCES desk_repository(app_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_document DROP CONSTRAINT scoped_document_repository",
        ),
        migrations.RunSQL(
            "ALTER TABLE desk_attachment ADD CONSTRAINT scoped_attachment_comment FOREIGN KEY (issue_id,comment_id) REFERENCES desk_comment(issue_id,id) DEFERRABLE INITIALLY DEFERRED",
            "ALTER TABLE desk_attachment DROP CONSTRAINT scoped_attachment_comment",
        ),
    ]
